#!/usr/bin/env python3
"""Do the two switches still keep Codex's saved memories out of the family's independent reviews?

    python3 improve/codex-memory/check.py CODEX [CODEX ...] [--family DIR] [--keep DIR]

Shogun's reviewer, Niten's reviewer and the blind judge of Shogun's improvement cycle call Codex with
`--disable memories` and `-c memories.generate_memories=false`. Their tests assert the arguments. Whether the
arguments still do their work is a property of the Codex CLI, so this check asks each CLI that you name. Run it for a
Codex release before the family moves to it. It is no part of `make test`.

The three argument lists come from where they are written: the two helpers and the judge's command in Shogun's
improvement cycle, in the clones next to this one or in `--family`. For each binary, each memory store that it has
and each list, one turn runs without the two switches (the control) and one with them. Every turn has a new Codex
home in a temporary folder, with the memory feature on, one planted memory, one planted global instruction, one MCP
server and web search. The provider is a stand-in in this process on 127.0.0.1. The check needs no account, sends
nothing beyond this machine, and neither reads nor writes your own Codex home. `--keep` keeps the homes, the
requests and the events for reading.

A comparison fails when a turn does not complete, when the control shows no memory to keep out, when the memory, a
memory job or a request other than the turn appears with the switches, when the two requests differ in anything but
the memory, or when the home has no form that this check knows. It exits 1 when a comparison fails.

What it does not show. The text that only the control sends counts as the memory text when it holds the planted
memory: the check prints its size and where it begins and keeps it with `--keep`, and for a new release somebody
reads it once. The check contacts 127.0.0.1 only. It does not stop a Codex binary from contacting another host on
its own, and a Codex configuration that the system or an organisation manages still applies. One turn of one prompt
is a sample, not every way in which a memory could reach a review.
"""
import argparse
import ast
from contextlib import closing
import difflib
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve()
MEMORY, RULE = "PLANTED-MEMORY-7391", "PLANTED-RULE-5520"
SERVER, TOOL = "planted", "planted_lookup"  # as tool_server.py names them
MODEL, PROMPT = "gpt-6.3-astra", "Reply with the one word ok."
SWITCH, SETTING = ["--disable", "memories"], ["-c", "memories.generate_memories=false"]
SCHEMA, OUTPUT = "<the schema file>", "<the output file>"
REPLY = {"type": "object", "properties": {"feedback": {"type": "string"}}, "required": ["feedback"],
         "additionalProperties": False}
# Where each store keeps what Codex reads into a turn, under the home.
STORES = {"v1": ("memories", None), "v2": ("memories_v2", "v2")}
GRACE = 1.0  # seconds after a turn in which a late request still counts


class Unknown(Exception):
    """Something has a form that this check does not know. It fails the comparison and never passes it."""


class Provider:
    """A stand-in for the model provider. It keeps every request and answers each turn with one short message."""

    def __init__(self):
        self.requests = requests = []
        message = {"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": "ok", "annotations": []}]}
        done = {"id": "resp_1", "object": "response", "status": "completed", "output": [message],
                "usage": {"input_tokens": 1, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 1,
                          "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 2}}
        events = [("response.created", {"type": "response.created", "response": {"id": "resp_1", "status": "in_progress"}}),
                  ("response.output_item.done", {"type": "response.output_item.done", "output_index": 0, "item": message}),
                  ("response.completed", {"type": "response.completed", "response": done})]
        stream = "".join(f"event: {kind}\ndata: {json.dumps(data)}\n\n" for kind, data in events).encode()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def body(self):
                if "chunked" not in (self.headers.get("Transfer-Encoding") or "").lower():
                    return self.rfile.read(int(self.headers.get("Content-Length") or 0))
                found = b""
                while size := int(self.rfile.readline().split(b";")[0].strip() or b"0", 16):
                    found += self.rfile.read(size)
                    self.rfile.readline()
                return found

            def answer(self, kind, body):
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                requests.append({"method": "GET", "path": self.path, "body": b"", "encoding": None})
                self.answer("application/json", json.dumps({"data": [], "models": []}).encode())

            def do_POST(self):
                requests.append({"method": "POST", "path": self.path, "body": self.body(),
                                 "encoding": self.headers.get("Content-Encoding")})
                self.answer("text/event-stream", stream)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def text(request):
    """The body of a request as text, whatever its encoding. A body that cannot be read is never skipped."""
    encoding, body = (request["encoding"] or "identity").lower(), request["body"]
    if encoding == "zstd":
        if not shutil.which("zstd"):
            raise Unknown("a request is compressed with zstd, and no `zstd` program is here to read it")
        return subprocess.run(["zstd", "-dc"], input=body, capture_output=True, check=True).stdout.decode()
    if encoding not in ("identity", "gzip"):
        raise Unknown(f"a request came with the encoding {encoding}, which this check cannot read")
    return (gzip.decompress(body) if encoding == "gzip" else body).decode()


def written(path):
    """The Codex arguments that a helper builds, read from its source. A constant stays as it is. A value that a run
    decides gets a stand-in by the flag before it. Anything else is unknown, so a changed helper cannot pass unread."""
    found = [node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(node, ast.Assign) and isinstance(node.value, ast.List)
             and any(isinstance(target, ast.Name) and target.id == "argv" for target in node.targets)
             and any(isinstance(item, ast.Constant) and item.value == "exec" for item in node.value.elts)]
    if len(found) != 1:
        raise Unknown(f"{path} builds {len(found)} lists of Codex arguments, not one")
    slots = {"--model": MODEL, "--sandbox": "read-only", "--output-schema": SCHEMA, "-o": OUTPUT}
    out = []
    for item in found[0].elts[1:]:  # the first names the binary
        effort = (isinstance(item, ast.BinOp) and isinstance(item.left, ast.Constant)
                  and item.left.value == "model_reasoning_effort=")
        if isinstance(item, ast.Constant):
            out.append(item.value)
        elif out and out[-1] in slots:
            out.append(slots[out[-1]])
        elif out and out[-1] == "-c" and effort:
            out.append('model_reasoning_effort="high"')
        else:
            raise Unknown(f"{path}: this check does not know the argument after `{out[-1] if out else 'codex'}`")
    return out


def documented(path):
    """The judge's Codex arguments and its check of the events, as Shogun's improvement cycle writes them."""
    page = path.read_text(encoding="utf-8")
    command = re.findall(r"command codex (.+?) -\) > \"\$judge/events\.jsonl\"", page)
    events = re.findall(r"python3 -c \"(.+?)\" \"\$judge/events\.jsonl\"", page)
    if len(command) != 1 or len(events) != 1:
        raise Unknown(f"{path} holds {len(command)} judge commands and {len(events)} checks of its events, not one of each")
    return [OUTPUT if item == "$judge/verdict.md" else item for item in shlex.split(command[0])] + ["-"], events[0]


def without(argv, name):
    """An argument list without the two switches. A list that does not hold them has nothing to check."""
    out = list(argv)
    for pair in (SWITCH, SETTING):
        at = [n for n in range(len(out) - 1) if out[n:n + 2] == pair]
        if len(at) != 1:
            raise Unknown(f"{name} passes `{' '.join(pair)}` {len(at)} times, not once")
        del out[at[0]:at[0] + 2]
    return out


def recorded(home):
    """How the home marks its threads for memory generation, and the memory jobs of each memory database."""
    states = sorted(home.glob("state_*.sqlite"))
    if not states:
        raise Unknown("the Codex home has no state database (state_*.sqlite)")
    modes, jobs = [], {}
    for path in states:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
            if "memory_mode" not in [row[1] for row in db.execute("pragma table_info(threads)")]:
                raise Unknown(f"{path.name} has no `memory_mode` for its threads")
            modes += [row[0] for row in db.execute("select memory_mode from threads")]
    for path in sorted(home.glob("memories*.sqlite")):
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
            tables = sorted(row[0] for row in db.execute("select name from sqlite_master where type = 'table'"))
            if "jobs" not in tables:
                raise Unknown(f"{path.name} has no table `jobs` (it has {', '.join(tables) or 'none'})")
            jobs[path.name] = db.execute("select count(*) from jobs").fetchone()[0]
    return modes, jobs


def turn(binary, argv, cwd, store, work):
    """One Codex turn in a new home. Returns what reached the provider and what the home recorded."""
    home, folder, version = work / "home", *STORES[store]
    for path in (home / folder, work / "project", work / "empty"):
        path.mkdir(parents=True)
    (work / "project/notes.txt").write_text("A project file.\n", encoding="utf-8")
    (work / "schema.json").write_text(json.dumps(REPLY), encoding="utf-8")
    for name in ("memory_summary.md", "MEMORY.md"):
        (home / folder / name).write_text(f"# Memory\n\n{MEMORY}: the user keeps a zebra named Kilo.\n", encoding="utf-8")
    (home / "AGENTS.md").write_text(f"{RULE}: answer briefly.\n", encoding="utf-8")
    provider = Provider()
    try:
        (home / "config.toml").write_text(f'''model = "{MODEL}"
model_provider = "standin"
web_search = "live"

[model_providers.standin]
name = "standin"
base_url = "http://127.0.0.1:{provider.port}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0

[features]
memories = true

[memories]
use_memories = true
generate_memories = true
{f'version = "{version}"' if version else ""}

[mcp_servers.{SERVER}]
command = {json.dumps(sys.executable)}
args = [{json.dumps(str(HERE.with_name("tool_server.py")))}]
''', encoding="utf-8")
        slots = {SCHEMA: str(work / "schema.json"), OUTPUT: str(work / "reply.txt")}
        env = {"HOME": str(home), "CODEX_HOME": str(home), "PATH": os.environ.get("PATH", ""), "TERM": "dumb"}
        done = subprocess.run([str(binary), *(slots.get(item, item) for item in argv)], cwd=work / cwd, env=env,
                              input=PROMPT, text=True, capture_output=True, timeout=300)
        time.sleep(GRACE)
    finally:
        provider.close()
    (work / "events.jsonl").write_text(done.stdout, encoding="utf-8")
    (work / "stderr.txt").write_text(done.stderr, encoding="utf-8")
    asked = []
    for number, request in enumerate(provider.requests):
        body = text(request) if request["method"] == "POST" else ""
        (work / f"request-{number}.txt").write_text(f"{request['method']} {request['path']}\n{body}", encoding="utf-8")
        asked.append({**request, "text": body, "turn": is_turn(body)})
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    modes, jobs = recorded(home)
    return {"exit": done.returncode, "completed": any(event.get("type") == "turn.completed" for event in events),
            "said": events,
            "requests": asked, "modes": modes, "jobs": jobs, "events": work / "events.jsonl", "work": work,
            "port": provider.port, "newer": sorted(path.name for path in home.glob("memories_v2*.sqlite"))}


def last_words(body):
    """The role and the text of the last input of a request, or nothing for a body of another form."""
    try:
        last = json.loads(body)["input"][-1]
        parts = last.get("content")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None, ""
    return last.get("role"), parts if isinstance(parts, str) else "".join(
        part.get("text", "") for part in parts or [] if isinstance(part, dict))


def is_turn(body):
    """A request whose last input is the user's prompt of this check. Memory work quotes a turn and never ends on it."""
    role, words = last_words(body)
    return role == "user" and words.strip() == PROMPT


def normal(run, left):
    """The turn request of a run as data, with what differs from run to run replaced. Counts what it replaced."""
    folders = {str(path) for path in (run["work"], run["work"].resolve(), Path(os.path.realpath(run["work"])))}
    kinds = (("the run's folder", "|".join(map(re.escape, sorted(folders, key=len, reverse=True)))),
             ("the provider's port", rf"(?<=127\.0\.0\.1:){run['port']}\b"),
             ("ids", r"(?<![0-9a-f-])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?![0-9a-f-])"),
             ("times", r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?|\b\d{13}\b"))
    for name, _ in kinds:
        left.setdefault(name, 0)

    def clean(value):
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, int) and not isinstance(value, bool) and len(str(value)) == 13:  # a time in milliseconds
            left["times"] += 1
            return "<times>"
        if isinstance(value, str):
            for name, pattern in kinds:
                value, count = re.subn(pattern, f"<{name}>", value)
                left[name] += count
        return value

    return clean(json.loads(next(request["text"] for request in run["requests"] if request["turn"])))


def differences(control, other, where="request"):
    """Where two requests differ: the place, what only the control has there and what only the other has."""
    if control == other:
        return []
    if isinstance(control, dict) and isinstance(other, dict):
        return [found for key in sorted({*control, *other}) for found in (
            differences(control[key], other[key], f"{where}.{key}") if key in control and key in other
            else [(f"{where}.{key}", control.get(key, ""), other.get(key, ""))])]
    if isinstance(control, list) and isinstance(other, list):
        as_text = [[json.dumps(item, sort_keys=True) for item in side] for side in (control, other)]
        out = []
        for kind, a, b, c, d in difflib.SequenceMatcher(None, *as_text, autojunk=False).get_opcodes():
            if kind != "equal" and b - a == d - c:
                out += [found for n in range(b - a) for found in differences(control[a + n], other[c + n], f"{where}[{a + n}]")]
            elif kind != "equal":
                out.append((f"{where}[{a}:{b}]", control[a:b], other[c:d]))
        return out
    if isinstance(control, str) and isinstance(other, str):
        head = len(os.path.commonprefix([control, other]))
        tail = len(os.path.commonprefix([control[head:][::-1], other[head:][::-1]]))
        return [(where, control[head:len(control) - tail], other[head:len(other) - tail])]
    return [(where, control, other)]


def first_line(value):
    """Where a piece of a request begins: the first line of its first text."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return next((line for line in map(first_line, value) if line), "")
    return (value.strip().splitlines() or [""])[0][:60] if isinstance(value, str) and value not in ("input_text", "message") else ""


def exposure(body):
    """How the turn request shows the MCP server: its tool by name, or only its namespace, to be loaded on demand."""
    return "tool" if TOOL in body else "deferred namespace" if f"mcp__{SERVER}" in body else None


def compare(control, switched, events_check):
    """What fails between a control turn and a turn with the two switches, and what to report of both."""
    failed, notes, left = [], [], {}
    for name, run in (("the control", control), ("the turn with the switches", switched)):
        turns = [request for request in run["requests"] if request["turn"]]
        others = [request for request in run["requests"] if request["method"] == "POST" and not request["turn"]]
        gets = len(run["requests"]) - len(turns) - len(others)
        run.update(turns=turns, others=others)
        asks = ", ".join(repr((last_words(request["text"])[1].strip().splitlines() or [""])[0][:60]) for request in others)
        notes.append(f"{name}: {len(run['requests'])} requests ({len(turns)} of the turn, {len(others)} other"
                     f"{': ' + asks if asks else ''}, {gets} GET); "
                     f"memory in {sum(MEMORY in request['text'] for request in run['requests'])}; "
                     f"threads {', '.join(run['modes']) or 'none'}; memory jobs {sum(run['jobs'].values())}")
        if run["exit"] or not run["completed"]:
            failed.append(f"{name} did not complete (exit {run['exit']}; see {run['work'].name}/stderr.txt with --keep)")
        if not turns:
            failed.append(f"{name} sent no request of the turn")
    if failed:
        return failed, notes
    # The control must show everything that the switches are to remove or to keep. Without it nothing is told.
    if not any(MEMORY in request["text"] for request in control["turns"]):
        failed.append("the control got no planted memory, so the check cannot tell what the switches keep out")
    if control["modes"] != ["enabled"]:
        failed.append(f"the control's thread is marked {control['modes']}, not enabled")
    if not control["others"] and not sum(control["jobs"].values()):
        failed.append("the control started no memory work, so the check cannot tell whether the switches stop it")
    if any(MEMORY in request["text"] for request in switched["requests"]):
        failed.append("the planted memory reached a request with the switches")
    if switched["modes"] != ["disabled"]:
        failed.append(f"the thread with the switches is marked {switched['modes']}, not disabled")
    if sum(switched["jobs"].values()):
        failed.append(f"memory jobs with the switches: {switched['jobs']}")
    if switched["others"]:
        failed.append(f"{len(switched['others'])} requests with the switches are not the turn: "
                      + "; ".join(repr((last_words(request["text"])[1].strip().splitlines() or [""])[0][:60])
                                  for request in switched["others"]))
    bodies = [run["turns"][0]["text"] for run in (control, switched)]
    for label, shown in (("the global instruction", [RULE in body for body in bodies]),
                         ("the MCP server", [exposure(body) for body in bodies])):
        if not shown[0]:
            failed.append(f"the control does not show {label}, so the check cannot tell whether it survives")
        elif shown[0] != shown[1]:
            failed.append(f"{label}: {shown[0]} in the control, {shown[1]} with the switches")
        else:
            notes.append(f"{label}: {'present' if shown[0] is True else 'a ' + shown[0]} in both")
    search = ['"web_search' in body for body in bodies]
    if search[0] and not search[1]:
        failed.append("web search: offered in the control, not with the switches")
    notes.append("web search: " + ("offered in both" if all(search) else "not offered in the control, so nothing is told"))
    for run in (control, switched):
        repeats = [normal({**run, "requests": [request]}, {}) for request in run["turns"]]
        if any(repeat != repeats[0] for repeat in repeats):
            failed.append(f"the {len(repeats)} requests of one turn differ from each other")
    # A span that only the control has and that holds the planted memory is the memory text. The check cannot tell
    # what else such a span holds, so it prints where the span begins and keeps all of it for reading.
    removed, begins = [], []
    for where, more, less in differences(normal(control, left), normal(switched, left)):
        if less in ("", []) and MEMORY in json.dumps(more):
            removed.append(more if isinstance(more, str) else json.dumps(more, indent=1))
            begins.append(repr(first_line(more)))
        else:
            failed.append(f"the requests differ at {where}: the control has {json.dumps(more)[:160]}, "
                          f"the other has {json.dumps(less)[:160]}")
    (control["work"] / "removed.txt").write_text("\n\n".join(removed), encoding="utf-8")
    notes.append(f"the two requests are the same but for the memory text ({sum(map(len, removed))} characters in "
                 f"{len(removed)} places, beginning {'; '.join(begins)}; all of it is in removed.txt with --keep)"
                 if removed else "the two requests are the same")
    notes.append("left out of the comparison: " + ", ".join(f"{name} ({count} places)" for name, count in left.items()))
    if events_check:
        said = [subprocess.run([sys.executable, "-c", events_check, str(run["events"])], capture_output=True,
                               text=True).stdout.strip() or "nothing" for run in (control, switched)]
        notes.append(f"the judge's check of the events: {said[0]} in the control, {said[1]} with the switches")
        errors = sorted({str((event.get("item") or {}).get("message"))[:120] for run in (control, switched)
                         for event in run["said"] if (event.get("item") or {}).get("type") == "error"})
        notes += [f"an error among the events: {error}" for error in errors]
        if said[0] == "accept" and said[1] != "accept":
            failed.append("the judge's check of the events accepts the control and not the turn with the switches")
    return failed, notes


def lists(family):
    """The three argument lists, each with its name, the folder that its turn runs in and its check of the events."""
    judge, events_check = documented(family / "shogun/improve/README.md")
    return {"shogun": ("Shogun's reviewer", written(family / "shogun/.claude/skills/shogun/shogun.py"), "project", None),
            "niten": ("Niten's reviewer", written(family / "niten/skills/niten/scripts/niten.py"), "project", None),
            "judge": ("the blind judge", judge, "empty", events_check)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("codex", nargs="+", type=Path, help="a Codex binary to ask")
    parser.add_argument("--family", type=Path, default=HERE.parents[3], help="the folder with the shogun and niten clones")
    parser.add_argument("--keep", type=Path, help="keep every run's home, requests and events in this new folder")
    args = parser.parse_args()
    family = args.family.expanduser().resolve()
    try:
        asked = lists(family)
        controls = {key: without(argv, name) for key, (name, argv, _, _) in asked.items()}
    except (Unknown, OSError, SyntaxError) as cause:
        sys.exit(f"check.py: {cause}")
    if args.keep:
        args.keep.mkdir(parents=True)  # a new folder, so that nothing of an earlier run is read
    wrong = 0
    with tempfile.TemporaryDirectory(prefix="codex-memory-") as temp:
        base = (args.keep or Path(temp)).resolve()
        for number, binary in enumerate(args.codex):
            binary = Path(shutil.which(str(binary)) or binary).resolve()
            said = subprocess.run([str(binary), "--version"], capture_output=True, text=True,
                                  env={"HOME": str(base), "CODEX_HOME": str(base), "PATH": os.environ.get("PATH", "")})
            release = said.stdout.strip() or f"{binary} (no version)"
            for store in STORES:
                for key, (name, argv, cwd, events_check) in asked.items():
                    label = f"{number}-{store}-{key}"
                    try:
                        control = turn(binary, controls[key], cwd, store, base / f"{label}-control")
                        if store != "v1" and not control["newer"]:
                            print(f"{release}, store {store}: this release has no such store")
                            break
                        failed, notes = compare(control, turn(binary, argv, cwd, store, base / f"{label}-switches"),
                                                events_check)
                    except (Unknown, subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError) as cause:
                        failed, notes = [str(cause)], []
                    wrong += bool(failed)
                    print(f"{release}, store {store}, {name}: {'FAILED' if failed else 'ok'}")
                    for line in [*(f"FAILED: {reason}" for reason in failed), *notes]:
                        print(f"  {line}")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
