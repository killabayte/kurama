"""Kurama V1. Run in the primary Git worktree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

from .clients import graph_tool, plugin, screen, tools
from .engine import BUILD, Engine, budget, report
from .retro import render, retro
from .store import (ROOT, Stop, create, load, locked, logged, now, packets, project, read, repo, save,
                    validate)

NEW = ("run", "research", "plan")


def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return n


def parser():
    p = argparse.ArgumentParser(prog="kurama", description=__doc__)
    p.add_argument("--version", action="version", version="Kurama 1.7.0")
    p.add_argument("--family", type=Path, default=os.getenv("KURAMA_FAMILY", ROOT.parent),
                   help="trusted parent of the sibling checkouts, used for new runs")
    p.add_argument("--models", type=Path, default=ROOT/"models.json")
    cmd = p.add_subparsers(dest="action", required=True)
    check = cmd.add_parser("doctor", help="check dependencies without starting a model")
    check.add_argument("--local", action="store_true", help="skip the Exa check")
    cmd.add_parser("list", help="list local runs for this worktree")
    for name in NEW:
        c = cmd.add_parser(name, help="read task on stdin and stop after research" if name == "research"
                           else "read task on stdin and stop for plan approval")
        c.add_argument("--repo", action="append", default=[], help="additional target Git worktree")
        c.add_argument("--turns", action="store_true", help="stdin is a JSON array of original messages")
        c.add_argument("--local", action="store_true", help="disable external research for Shinobi")
        c.add_argument("--memory", action="append", default=[], metavar="FILE",
                       help="Omokage context packet for one reader")
        c.add_argument("--max-calls", type=positive, default=32)
        c.add_argument("--max-repairs", type=int, default=3)
    for name in ("resume", "approve", "clarify", "implement", "verify", "budget", "status", "rate", "retro",
                 "stop"):
        c = cmd.add_parser(name)
        c.add_argument("id")
        if name == "approve":
            c.add_argument("key", help="exact approval_key returned with the plan")
        if name == "retro":
            c.add_argument("--text", action="store_true", help="print plain lines and a table, not JSON")
        if name == "resume":
            c.add_argument("--retry", action="store_true", help="acknowledge possible partial effects")
            c.add_argument("--extend", type=positive, default=0, help="additional model call units")
    return p


def doctor(family, models, local):
    config = read(models)
    validate(config)
    deps = tools(family)
    missing = [str(p) for key, p in deps.items() if not p.is_file() and not (local and key == "exa")]
    clients = {name:shutil.which(name) for name in ("git", "claude", "codex")}
    errors = []
    if not local and clients["claude"]:
        try:
            plugin(deps["exa"])
        except (OSError, ValueError, Stop, subprocess.SubprocessError) as exc:
            errors.append("Exa check failed. "+str(exc))
    return {"ready": not missing and all(clients.values()) and not errors, "local": local,
            "missing": missing, "clients": clients, "errors": errors, "models": config,
            "omokage": (family/"omokage/omokage.py").is_file(), "graph": graph_tool(family),
            "scope": "Delivery dependencies only. Authentication and model access untested."}


def execute(args):
    action, began = args.action, now()
    family = args.family.expanduser().resolve()
    local = getattr(args, "local", False) or os.getenv("SHINOBI_OFFLINE") == "1"
    if action == "doctor":
        return doctor(family, args.models, local)
    root = str(repo(Path.cwd()))
    if action == "list":
        runs = [read(p) for p in (project(root)/"runs").glob("*/state.json")]
        return [{k:s[k] for k in ("id", "updated", "phase")} for s in
                sorted(runs, key=lambda r:r["updated"], reverse=True)]
    memory = []  # A new run reads every packet below. Their values seed the pause filter.
    if action in NEW:
        raw = sys.stdin.read()
        turns = json.loads(raw) if args.turns else [raw]
        if not isinstance(turns, list):
            raise Stop("Use a JSON array of messages")
        if args.max_repairs < 0:
            raise Stop("Use a nonnegative repair limit")
        screen(family, turns)
        memory = packets(args.memory)
        if memory:
            screen(family, [fact[k] for row in memory for fact in row["payload"]["facts"]
                            for k in ("value", "source")], "memory packet")
        targets = [root]+[str(repo(p)) for p in args.repo]
        folder = create(targets, family, read(args.models), turns, args.max_calls, args.max_repairs,
                        local, memory, action == "research")
        args.id = folder.name
        print("Run "+folder.name, file=sys.stderr, flush=True)
    folder, state = load(root, args.id)
    if action == "status":
        return report(state, folder)
    if action == "budget":
        return budget(state, folder)
    if action == "retro":
        return render(retro(state, folder)) if args.text else retro(state, folder)
    with locked(state["repos"]):
        folder, state = load(root, args.id)
        # A new run has its first saved step already. Another command starts when it holds the lock.
        with logged(folder, state, action, began if action in NEW else now()):
            return advance(args, folder, state, memory)


def advance(args, folder, state, memory):
    """One command that can change the run. The caller holds the lock."""
    action, engine = args.action, Engine(folder, state)
    engine.c.values += [fact["value"] for row in memory for fact in row["payload"]["facts"]]
    if action == "rate":
        return engine.rate(sys.stdin.read())
    if action == "stop":
        engine.stop()
        return report(state, folder, engine.c)
    if action == "approve":
        engine.approve(args.key)
        return report(state, folder, engine.c)
    if action == "implement" and state["phase"] not in BUILD:
        raise Stop("Implementation requires a currently approved plan")
    if action == "verify":
        if state["phase"] not in ("verify", "done"):
            raise Stop("Verification requires a completed Niten execution")
        # An unfinished run still needs its memory checks. A recorded result does not.
        engine.fresh()
        if state["phase"] == "done":
            engine.check()
            engine.step("verify", "new acceptance check", result=None, verdict=None)
        # An explicit verification alone must not trigger edits.
        engine.check()
        engine.verify()
        return report(state, folder, engine.c)
    if action == "clarify":
        text = sys.stdin.read()
        screen(state["family"], [text])
        engine.clarify(text)
    if action in ("implement", "resume"):
        # Before any retry or budget change. A refused command changes nothing.
        engine.fresh()
    if action == "resume":
        if args.retry:
            engine.retry()
        if args.extend:
            state["max_calls"] += args.extend
            save(folder, state, "user extended budget")
    engine.drive(action == "resume")
    return report(state, folder, engine.c)


def trap():
    """SIGTERM and a closed terminal (SIGHUP) end a command as Ctrl-C does, so that `invoke` stops its client. zsh
    sends SIGHUP twice when its terminal closes: after the first signal the rest are ignored, and the cleanup ends.
    A signal that the caller ignores, as `nohup` does, or handles stays as it is."""
    ours = [name for name in (signal.SIGTERM, signal.SIGHUP) if signal.getsignal(name) == signal.SIG_DFL]
    def interrupt(*_):
        for name in ours:
            signal.signal(name, signal.SIG_IGN)
        raise KeyboardInterrupt
    for name in ours:
        signal.signal(name, interrupt)


def main(argv=None):
    os.umask(0o077)
    trap()
    args = parser().parse_args(argv)
    try:
        out = execute(args)
        # Plain lines, not JSON: a copy from the terminal must run as shown.
        lines = out.pop("checks", []) if isinstance(out, dict) else []
        print(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=2))
        sys.stderr.write("".join(line+"\n" for line in lines))
        if isinstance(out, dict) and (out.get("ready") is False or out.get("phase") == "needs_input"):
            return 2
        if args.action == "verify" and out.get("phase") != "done":
            return 1
        return 0
    except KeyboardInterrupt:
        print("Interrupted. Check status before retrying.", file=sys.stderr)
        return 130
    except (OSError, Stop, ValueError, TypeError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        print(json.dumps({"run": getattr(args, "id", None), "error": str(exc)}, ensure_ascii=False),
              file=sys.stderr)
        return 2
