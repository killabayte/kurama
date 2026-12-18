"""Kurama V1. Run in the primary Git worktree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .clients import invoke, plugin, required, screen, tools
from .engine import Engine, budget, report
from .store import ROOT, Stop, create, load, locked, project, read, repo, save, validate

NEW = ("run", "research", "plan")


def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return n


def parser():
    p = argparse.ArgumentParser(prog="kurama", description=__doc__)
    p.add_argument("--family", type=Path, default=os.getenv("KURAMA_FAMILY", os.getenv("MURAKUMO_FAMILY", ROOT.parent)),
                   help="trusted parent of the five sibling checkouts, used for new runs")
    p.add_argument("--models", type=Path, default=ROOT/"models.json")
    cmd = p.add_subparsers(dest="action", required=True)
    cmd.add_parser("doctor", help="check dependencies without starting a model")
    cmd.add_parser("list", help="list local runs for this worktree")
    cmd.add_parser("optimize", help="open an independent interactive Tengu review")
    for name in NEW:
        c = cmd.add_parser(name, help="read task on stdin and stop after research" if name == "research"
                           else "read task on stdin and stop for plan approval")
        c.add_argument("--repo", action="append", default=[], help="additional target Git worktree")
        c.add_argument("--turns", action="store_true", help="stdin is a JSON array of original messages")
        c.add_argument("--local", action="store_true", help="disable external research for Shinobi")
        c.add_argument("--max-calls", type=positive, default=32)
        c.add_argument("--max-repairs", type=int, default=3)
    for name in ("resume", "approve", "clarify", "implement", "verify", "budget", "status"):
        c = cmd.add_parser(name)
        c.add_argument("id")
        if name == "approve":
            c.add_argument("key", help="exact approval_key returned with the plan")
        if name == "resume":
            c.add_argument("--retry", action="store_true", help="acknowledge possible partial effects")
            c.add_argument("--extend", type=positive, default=0, help="additional model call units")
    return p


def doctor(family, models):
    config = read(models)
    validate(config)
    deps = tools(family)
    missing = [str(p) for p in deps.values() if not p.is_file()]
    for path in (deps["shinobi"].with_name("sources.py"), deps["shinobi"].with_name("report.py"),
                 deps["shogun"].with_name("plan-standard.md"),
                 deps["niten"].with_name("snapshot.py"), deps["niten"].with_name("verdict.schema.json"),
                 deps["shinobi"].parents[1]/"SKILL.md", family/"kagami/skills/kagami/SKILL.md",
                 family/"tengu/frontier.json"):
        if not path.is_file():
            missing.append(str(path))
    clients = {name:shutil.which(name) for name in ("git", "claude", "codex")}
    errors = []
    try:
        plugin(deps["exa"])
    except (OSError, ValueError, Stop, subprocess.SubprocessError) as exc:
        errors.append("Exa check failed. "+str(exc))
    if clients["codex"]:
        try:
            data = invoke(["codex", "debug", "models"], family, os.environ, timeout=30)
            available = {m["slug"]:{level["effort"] for level in m["supported_reasoning_levels"]}
                         for m in data["models"]}
            for name in ("shogun", "niten", "kagami"):
                cfg = config[name]
                model = cfg.get("reviewer", cfg["model"])
                effort = cfg.get("reviewer_effort", cfg["effort"])
                if effort not in available.get(model, ()):
                    errors.append(f"{name} requires {model} {effort}, absent from this catalog")
        except (KeyError, OSError, Stop, subprocess.SubprocessError) as exc:
            errors.append("Codex catalog unavailable. "+str(exc))
    return {"ready": not missing and all(clients.values()) and not errors,
            "missing": missing, "clients": clients, "errors": errors, "models": config,
            "scope": "Local dependencies and catalog only. Provider authentication untested."}


def optimize(family):
    helper = required(tools(family)["tengu"])
    pair = invoke([sys.executable, helper, "--show"], family, os.environ)
    if pair["claude_effort"] != "max" or pair["codex_effort"] not in ("max", "ultra"):
        raise Stop("Tengu needs two frontier models at maximum effort")
    skill = family/"tengu/skills/tengu/SKILL.md"
    prompt = ("Run the following independent review in the current family directory. "
              "Only use public and local evidence. Do not publish or edit any target.\n"+
              skill.read_text(encoding="utf-8").replace("$"+"{CLAUDE_SKILL_DIR}", str(skill.parent)))
    env = {**os.environ, "TENGU_PAIR": json.dumps(pair), "CLAUDE_CODE_EFFORT_LEVEL": "max"}
    subprocess.run(["claude", "--model", pair["claude"], "--effort", "max", "--disallowedTools",
                    "Agent,Task", "--", prompt], cwd=family, env=env, check=True)
    return {"status": "interactive Tengu session ended"}


def execute(args):
    action = args.action
    family = args.family.expanduser().resolve()
    if action == "doctor":
        return doctor(family, args.models)
    if action == "optimize":
        return optimize(family)
    root = str(repo(Path.cwd()))
    if action == "list":
        runs = [read(p) for p in (project(root)/"runs").glob("*/state.json")]
        return [{k:s[k] for k in ("id", "updated", "phase")} for s in
                sorted(runs, key=lambda r:r["updated"], reverse=True)]
    if action in NEW:
        raw = sys.stdin.read()
        turns = json.loads(raw) if args.turns else [raw]
        if not isinstance(turns, list):
            raise Stop("Use a JSON array of messages")
        if args.max_repairs < 0:
            raise Stop("Use a nonnegative repair limit")
        screen(family, turns)
        targets = [root]+[str(repo(p)) for p in args.repo]
        folder = create(targets, family, read(args.models), turns, args.max_calls, args.max_repairs, args.local)
        args.id = folder.name
        print("Run "+folder.name, file=sys.stderr, flush=True)
    folder, state = load(root, args.id)
    if action == "status":
        return report(state, folder)
    if action == "budget":
        return budget(state, folder)
    with locked(state["repos"]):
        folder, state = load(root, args.id)
        engine = Engine(folder, state)
        if action == "approve":
            engine.approve(args.key)
            return report(state, folder)
        if action == "implement" and state["phase"] not in ("ready", "work", "code_review"):
            raise Stop("Implementation requires a currently approved plan")
        if action == "verify":
            if state["phase"] not in ("verify", "done"):
                raise Stop("Verification requires a completed Niten execution")
            if state["phase"] == "done":
                engine.check()
                engine.step("verify", "new acceptance check", result=None, verdict=None)
            # An explicit verification alone must not trigger edits.
            engine.check()
            engine.verify()
            return report(state, folder)
        if action == "clarify":
            text = sys.stdin.read()
            screen(state["family"], [text])
            engine.clarify(text)
        if action == "resume":
            if args.retry:
                engine.retry()
            if args.extend:
                state["max_calls"] += args.extend
                save(folder, state, "user extended budget")
        engine.drive(until_research=action == "research")
        return report(state, folder)


def main(argv=None):
    os.umask(0o077)
    args = parser().parse_args(argv)
    try:
        out = execute(args)
        print(json.dumps(out, ensure_ascii=False, indent=2))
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
