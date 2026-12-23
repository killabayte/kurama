#!/usr/bin/env python3
"""Do the two switches still keep Codex's saved memories out of the family's independent reviews?

    python3 improve/codex-memory/check.py CODEX [CODEX ...] [--family DIR] [--keep DIR]

Shogun's reviewer, Niten's reviewer and the blind judge of Shogun's improvement cycle call Codex with
`--disable memories` and `-c memories.generate_memories=false`. Shogun's and Niten's tests assert the switches of the
two reviewers; the judge's command stands in Shogun's improvement page, and no test of Shogun's holds it. What the
arguments do is a property of the Codex CLI, so this check asks each CLI that you name. Run it for a Codex release
before the family moves to it. It is no part of `make test`.

The three argument lists come from where they are written: the two helpers and the judge's command, in the clones
next to this one or in `--family`. Five values that a run decides get stand-ins: the model, the reasoning effort, the
sandbox mode `read-only`, the schema file and the output file. A helper that builds or passes its arguments in
another way than the one that `written` knows, or that names them anywhere else before Codex has started, stops
the check before any turn.

For each binary, each memory store and each list, one turn runs without the two switches (the control) and one with
them. Every turn has a new Codex home in a temporary folder, with the memory feature on, one planted memory, one
planted global instruction, one MCP server and web search. The provider is a stand-in on threads of this Python
process, bound to 127.0.0.1; the MCP server is a process of its own. The check needs no account and neither reads nor
writes your own Codex home. `--keep` keeps the homes, the events, the removed parts and a text of each request: its
method, target and headers and its decoded body, or why no body could be read. That text is no copy of the bytes.

A comparison fails when
- a turn does not complete, or a request of either turn cannot be read or did not arrive in full;
- the control shows nothing to keep out or to keep: no planted memory in its turn, a thread not marked `enabled`,
  no memory work that this check knows, which is a request marked `memory_consolidation` or a row in the `jobs`
  table of a memory database, no planted instruction or no MCP server. Another request of the control that can be
  read is printed and proves nothing: it neither fails the comparison nor counts as memory work;
- with the switches the planted memory is in a request (its target, its headers or its body, as sent and as decoded
  JSON), the thread is not marked `disabled`, the `jobs` table of a memory database has a row, or a request arrives
  that is not the turn. The same turn request sent again is counted and passes. No other traffic passes there;
- the two turn requests differ, after the replacements below, in anything but parts that hold the planted memory.
  They are compared as data, in which `true` is not `1`, after replacing the run's folder and the provider's address
  wherever they stand, and the ids and the start time of the turn in the places that `IDS` and `START` name. Where
  a whole message or list went with the switches, each item of each list in it must hold the planted memory;
- the planted instruction, the MCP server or web search is lost with the switches;
- the judge's check of the events gives no verdict, or accepts the control and not the other turn;
- the home, a memory database, an event or the newer store has a form that this check does not know.
It exits 1 when a comparison fails or a binary cannot be asked. A failure of one comparison or binary ends neither
the others nor the check.

What it does not show. A removed text that holds the planted memory counts as memory text, whatever else that one
text holds: the check prints its size and first line and keeps it in `removed.txt`, as compared, and somebody reads
it once for each store of a new release. The memory databases are read once, after the turn: a row that came and went is not
seen. Requests count until one second after Codex exits. One turn of one prompt is a sample, not every way in which a
memory could reach a review. The provider is bound to 127.0.0.1, and nothing here stops a Codex binary from
contacting another host: deny that from outside, as the compatibility page does on macOS. A Codex configuration that
the system or an organisation manages still applies.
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
from urllib.parse import unquote, urlsplit
import zlib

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
# The memory database of each store, as Codex 0.145.0, 0.167.0 and 0.180.0 name it. Another name is unknown.
DATABASES = {"v1": r"memories_\d+\.sqlite", "v2": r"memories_v2_\d+\.sqlite"}
GRACE = 1.0  # seconds after a turn in which a late request still counts
# What a helper may write where a run decides the value, as `ast.unparse` gives it, and the stand-in of each.
BINARY = r"'codex'|os\.getenv\('\w+', 'codex'\)"
SLOTS = {"--model": (r"\w+(\['\w+'\])?", MODEL),
         "--sandbox": (r"os\.getenv\('\w+'\) or 'read-only'", "read-only"),
         "--output-schema": (r"str\(\w+\)", SCHEMA),
         "-o": (r"str\(\w+\)", OUTPUT),
         "-c": (r"'model_reasoning_effort=' \+ (encode|json\.dumps)\(\w+(\['\w+'\])?\)", 'model_reasoning_effort="high"')}
# The places of a turn request that hold an id or the start time of the turn, as seen in Codex 0.145.0, 0.167.0 and
# 0.180.0. Only there are they left out of the comparison. META is a JSON text of its own and is compared as data.
ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
META = "client_metadata.x-codex-turn-metadata"
IDS = {"prompt_cache_key", "input[].id",
       *(f"client_metadata.{key}" for key in ("turn_id", "root_turn_id", "session_id", "thread_id",
                                              "x-codex-installation-id", "x-codex-window-id")),
       *(f"{META}.{key}" for key in ("installation_id", "session_id", "thread_id", "turn_id", "root_turn_id",
                                     "window_id", "context_window_id"))}
START = f"{META}.turn_started_at_unix_ms"
MEMORY_WORK = "memory_consolidation"  # `client_metadata.x-openai-subagent` of a request that consolidates memories
NOTHING = type("Nothing", (), {"__repr__": lambda self: "nothing"})()  # no value at a place, which `null` is not


class Unknown(Exception):
    """Something has a form that this check does not know. It fails the comparison and never passes it."""


# What a binary, a home or a request can do to a comparison. Each becomes a named failure and none ends the check.
TROUBLE = (Unknown, OSError, subprocess.SubprocessError, sqlite3.Error, ValueError, EOFError, zlib.error)


class Provider:
    """A stand-in for the model provider. It notes each request when its head arrives, whatever the method and also
    when the head is no HTTP, then reads the body, and answers a POST with one short message. `close` waits for
    every request that it began to read."""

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
            timeout = 10  # a body that never comes ends the read, and its request stays without one

            def log_message(self, *args):
                pass

            def __getattr__(self, name):  # every method, not GET and POST alone
                if name.startswith("do_"):
                    return self.any
                raise AttributeError(name)

            def send_error(self, code, message=None, explain=None):
                # A head that is no HTTP request reaches no method. It is counted too, as a request without a body.
                requests.append({"method": "?", "path": "?", "headers": [], "encoding": None, "body": None,
                                 "why": f"a request came with a head that is no HTTP ({code} {message})"})
                super().send_error(code, message, explain)

            def read(self, size):
                found = self.rfile.read(size)
                if len(found) != size:
                    raise EOFError("the body ended early")
                return found

            def body(self):
                if "chunked" not in (self.headers.get("Transfer-Encoding") or "").lower():
                    return self.read(int(self.headers.get("Content-Length") or 0))
                found = b""
                while size := int(self.rfile.readline().split(b";")[0].strip(), 16):
                    found += self.read(size)
                    self.rfile.readline()
                return found

            def any(self):
                request = {"method": self.command, "path": self.path, "headers": list(self.headers.items()),
                           "encoding": self.headers.get("Content-Encoding"), "body": None}
                requests.append(request)  # before the body, so that a request whose body never comes is counted
                request["body"] = self.body()
                kind, answer = (("text/event-stream", stream) if self.command == "POST" else
                                ("application/json", b'{"data": [], "models": []}'))
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

        class Server(ThreadingHTTPServer):
            daemon_threads = False  # `server_close` then waits for every request that it began to read

            def handle_error(self, request, client_address):
                pass  # the request stays without a body, and `text` names it

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def text(request):
    """The body of a request as text. A body that did not arrive in full or that this check cannot decode raises."""
    if request["body"] is None:
        raise Unknown(request.get("why") or f"the body of a {request['method']} {request['path']} did not arrive in full")
    encoding, body = (request["encoding"] or "identity").lower(), request["body"]
    try:
        if encoding == "zstd":
            if not shutil.which("zstd"):
                raise Unknown("a request is compressed with zstd, and no `zstd` program is here to read it")
            body = subprocess.run(["zstd", "-dc"], input=body, capture_output=True, check=True).stdout
        elif encoding == "gzip":
            body = gzip.decompress(body)
        elif encoding != "identity":
            raise Unknown(f"a request came with the encoding {encoding}, which this check cannot read")
        return body.decode("utf-8")
    except (OSError, EOFError, zlib.error, UnicodeDecodeError, subprocess.SubprocessError) as cause:
        raise Unknown(f"the body of a {request['method']} {request['path']} cannot be read as {encoding}: {cause}") from None


def strings(value):
    """Every text of decoded data: keys, values, and the texts of a value that is JSON itself."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value
        if value.startswith(("{", "[")):
            try:
                yield from strings(json.loads(value))
            except ValueError:
                pass


def last_words(data):
    """The role and the text of the last input of a request, or nothing for data of another form."""
    inputs = data.get("input") if isinstance(data, dict) else None
    last = inputs[-1] if isinstance(inputs, list) and inputs else None
    if not isinstance(last, dict):
        return None, ""
    parts = last.get("content")
    return last.get("role"), (parts if isinstance(parts, str) else "".join(
        part["text"] for part in (parts if isinstance(parts, list) else [])
        if isinstance(part, dict) and isinstance(part.get("text"), str))).strip()


def received(request, path):
    """A request with its body as text and as data and with its kind, and a text file of it: the method, the target,
    the headers and the decoded body, or why no body could be read. The turn is a POST to the responses whose last
    input is this check's prompt. Memory work is such a POST with the mark of MEMORY_WORK. A request that is both
    counts as memory work. A request without a readable body is unreadable. Everything else is unknown."""
    try:
        body, why = text(request), None
    except Unknown as cause:
        body, why = "", str(cause)
    path.write_text(f"{request['method']} {request['path']}\n"
                    + "".join(f"{name}: {value}\n" for name, value in request["headers"])
                    + "\n" + (f"<{why}>" if why else body), encoding="utf-8")
    try:
        data = json.loads(body) if body else None
    except ValueError:
        data = None
    posted = (request["method"] == "POST" and urlsplit(request["path"]).path.endswith("/responses")
              and isinstance(data, dict))
    mark = data.get("client_metadata") if posted else None
    kind = ("unreadable" if why else
            "memory" if isinstance(mark, dict) and mark.get("x-openai-subagent") == MEMORY_WORK else
            "turn" if posted and last_words(data) == ("user", PROMPT) else "unknown")
    return {**request, "text": body, "data": data, "kind": kind, "why": why}


def holds(request):
    """Whether the planted memory reached a request: its target, its headers or its body, as sent and decoded."""
    places = [unquote(request["path"]), *(value for _, value in request["headers"]), request["text"],
              *strings(request["data"])]
    return any(MEMORY in place for place in places)


def written(path):
    """The Codex arguments that a helper builds, read from its source. The helper must hold one list with `exec`,
    assign it to a name inside a function, and next pass that name as the first argument to one function of its own,
    called nowhere else, which starts it as the first argument of one `subprocess.Popen`, names it nowhere else up
    to the end of that call, and afterwards only passes it on or reads an item. A text of the list stays as it is.
    A value that a run decides must have the form in SLOTS and gets its stand-in. Anything else is unknown, and the
    check does not go on."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = list(ast.walk(tree))
    lists = [node for node in nodes if isinstance(node, ast.List)
             and any(isinstance(item, ast.Constant) and item.value == "exec" for item in node.elts)]
    if len(lists) != 1:
        raise Unknown(f"{path} builds {len(lists)} lists of Codex arguments, not one")
    homes = [(function, node) for function in nodes if isinstance(function, ast.FunctionDef)
             for node in ast.walk(function) if isinstance(node, ast.Assign) and node.value is lists[0]
             and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)]
    if not homes:
        raise Unknown(f"{path} does not assign its Codex arguments to one name inside a function")
    function, assign = homes[-1]  # the innermost function
    after = sorted((node for node in ast.walk(function) if isinstance(node, ast.Name)
                    and node.id == assign.targets[0].id
                    and (node.lineno, node.col_offset) >= (assign.end_lineno, assign.end_col_offset)),
                   key=lambda node: (node.lineno, node.col_offset))
    passed = [node for node in ast.walk(function) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and after and node.args and node.args[0] is after[0]]
    runners = [node for node in tree.body if isinstance(node, ast.FunctionDef) and passed
               and node.name == passed[0].func.id and node.args.args]
    calls = [node for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and runners and node.func.id == runners[0].name]
    if len(runners) != 1 or len(calls) != 1:
        raise Unknown(f"{path} does not pass its Codex arguments, as it built them, to one function of its own that "
                      "is called nowhere else")
    taken, inside = runners[0].args.args[0].arg, list(ast.walk(runners[0]))
    plain = {id(arg) for node in inside if isinstance(node, ast.Call) for arg in node.args}
    plain |= {id(node.value) for node in inside if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load)}
    started = [node for node in inside if isinstance(node, ast.Call) and ast.unparse(node.func) == "subprocess.Popen"
               and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id == taken]
    # Until Codex has started, any other use could change the list: a call that takes it as much as a method of
    # its own, before the call of `Popen` or among its other arguments, which Python evaluates before it starts.
    first = started[0].args[0] if len(started) == 1 else None
    done = (started[0].end_lineno, started[0].end_col_offset) if first else None
    if not first or any(isinstance(node, ast.Name) and node.id == taken and node is not first
                        and (id(node) not in plain or (node.lineno, node.col_offset) < done)
                        for node in inside):
        raise Unknown(f"{path}: `{runners[0].name}` does not start its first argument, as it got it, with "
                      "`subprocess.Popen`")
    first, *rest = lists[0].elts
    if not re.fullmatch(BINARY, ast.unparse(first)):
        raise Unknown(f"{path}: this check does not know the program `{ast.unparse(first)}`")
    out = []
    for item in rest:
        form, stand_in = SLOTS.get(out[-1] if out else None, (None, None))
        if isinstance(item, ast.Constant) and isinstance(item.value, str):
            out.append(item.value)
        elif form and re.fullmatch(form, ast.unparse(item)):
            out.append(stand_in)
        else:
            raise Unknown(f"{path}: this check does not know the argument `{ast.unparse(item)}` "
                          f"after `{out[-1] if out else 'codex'}`")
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
    """How the home marks its threads for memory generation, and the rows in the `jobs` table of each memory
    database, read once. A memory database with a name of neither store is unknown."""
    states = sorted(home.glob("state_*.sqlite"))
    if not states:
        raise Unknown("the Codex home has no state database (state_*.sqlite)")
    modes, jobs = [], {}
    for path in [*states, *sorted(home.glob("memories*.sqlite"))]:
        try:
            with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
                if path in states:
                    if "memory_mode" not in [row[1] for row in db.execute("pragma table_info(threads)")]:
                        raise Unknown(f"{path.name} has no `memory_mode` for its threads")
                    modes += [row[0] for row in db.execute("select memory_mode from threads")]
                    continue
                if not any(re.fullmatch(form, path.name) for form in DATABASES.values()):
                    raise Unknown(f"{path.name} is a memory database of a store that this check does not know")
                tables = sorted(row[0] for row in db.execute("select name from sqlite_master where type = 'table'"))
                if "jobs" not in tables:
                    raise Unknown(f"{path.name} has no table `jobs` (it has {', '.join(tables) or 'none'})")
                jobs[path.name] = db.execute("select count(*) from jobs").fetchone()[0]
        except sqlite3.Error as cause:
            raise Unknown(f"{path.name} cannot be read as a database: {cause}") from None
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
        done = subprocess.run([binary, *(slots.get(item, item) for item in argv)], cwd=work / cwd, env=env,
                              input=PROMPT, text=True, capture_output=True, timeout=300)
        time.sleep(GRACE)
    finally:
        provider.close()
    (work / "events.jsonl").write_text(done.stdout, encoding="utf-8")
    (work / "stderr.txt").write_text(done.stderr, encoding="utf-8")
    asked = [received(request, work / f"request-{number}.txt") for number, request in enumerate(provider.requests)]
    events = []
    for line in done.stdout.splitlines():
        if line.startswith("{"):
            try:
                events.append(json.loads(line))
            except ValueError:
                raise Unknown(f"an event of the turn is no JSON: {line[:80]}") from None
            if not isinstance(events[-1].get("item") or {}, dict):
                raise Unknown(f"an event of the turn has a form that this check does not know: {line[:80]}")
    modes, jobs = recorded(home)
    return {"exit": done.returncode, "completed": any(event.get("type") == "turn.completed" for event in events),
            "said": events, "requests": asked, "modes": modes, "jobs": jobs, "events": work / "events.jsonl",
            "work": work, "port": provider.port}


def normal(run, request, left):
    """A turn request as data, with what differs from run to run replaced: the run's folder and the provider's
    address in every text, and an id or the start time in the places that IDS and START name, when the value has
    that form. `left` counts each replacement by kind and place."""
    folders = {str(path) for path in (run["work"], run["work"].resolve(), Path(os.path.realpath(run["work"])))}
    anywhere = (("the run's folder", "|".join(map(re.escape, sorted(folders, key=len, reverse=True)))),
                ("the provider's address", rf"127\.0\.0\.1:{run['port']}\b"))
    for kind in ("the run's folder", "the provider's address", "ids", "the start time"):
        left.setdefault(kind, {})

    def note(kind, place, count=1):
        if count:
            left[kind][place] = left[kind].get(place, 0) + count

    def clean(value, place):
        if isinstance(value, dict):
            return {key: clean(item, f"{place}.{key}" if place else key) for key, item in value.items()}
        if isinstance(value, list):
            return [clean(item, f"{place}[]") for item in value]
        if place == START and type(value) is int:
            note("the start time", place)
            return "<the start time>"
        if not isinstance(value, str):
            return value
        if place == META:
            try:
                inner = json.loads(value)
            except ValueError:
                inner = None
            if isinstance(inner, dict):
                return clean(inner, place)
        if place in IDS and re.fullmatch(rf"(?:[a-z]+_)?{ID}(?::\d+)?", value):
            note("ids", place)
            return re.sub(ID, "<id>", value)
        for kind, pattern in anywhere:
            value, count = re.subn(pattern, f"<{kind}>", value)
            note(kind, place, count)
        return value

    return clean(request["data"], "")


def canon(value):
    """A value as JSON text, in which `true` is not `1` and `1` is not `1.0`."""
    return json.dumps(value, sort_keys=True)


def differences(control, other, where="request"):
    """Where two requests differ: the place, what only the control has there and what only the other has. An item of
    a list that one side lacks is a place of its own, also next to another such item."""
    if canon(control) == canon(other):
        return []
    if isinstance(control, dict) and isinstance(other, dict):
        return [found for key in sorted({*control, *other}) for found in (
            differences(control[key], other[key], f"{where}.{key}") if key in control and key in other
            else [(f"{where}.{key}", control.get(key, NOTHING), other.get(key, NOTHING))])]
    if isinstance(control, list) and isinstance(other, list):
        out = []
        for kind, a, b, c, d in difflib.SequenceMatcher(None, *(list(map(canon, side)) for side in (control, other)),
                                                        autojunk=False).get_opcodes():
            if kind != "equal" and b - a == d - c:
                out += [found for n in range(b - a) for found in differences(control[a + n], other[c + n], f"{where}[{a + n}]")]
            elif kind != "equal":
                out += [(f"{where}[{n}]", control[n], NOTHING) for n in range(a, b)]
                out += [(f"{where}[{n}] of the other", NOTHING, other[n]) for n in range(c, d)]
        return out
    if isinstance(control, str) and isinstance(other, str):
        head = len(os.path.commonprefix([control, other]))
        tail = len(os.path.commonprefix([control[head:][::-1], other[head:][::-1]]))
        return [(where, control[head:len(control) - tail], other[head:len(other) - tail])]
    return [(where, control, other)]


def texts(value):
    """The texts of a piece of a request: the piece itself, or every value named `text` in it."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [found for item in value for found in texts(item)]
    if not isinstance(value, dict):
        return []
    return [found for key, item in value.items()
            for found in (texts(item) if key == "text" or not isinstance(item, str) else [])]


def strangers(value):
    """The items of the lists in a removed piece that do not hold the planted memory. An item of a list can go on
    its own, so each must hold it. A text is one piece, whatever else it says."""
    if isinstance(value, dict):
        return [found for item in value.values() for found in strangers(item)]
    if isinstance(value, list):
        return [found for item in value
                for found in (strangers(item) if any(MEMORY in each for each in strings(item)) else [item])]
    return []


def declared(data):
    """The tool declarations of a turn request: its own list and the list of each input."""
    inputs = data.get("input") if isinstance(data.get("input"), list) else []
    lists = [data.get("tools"), *(item.get("tools") for item in inputs if isinstance(item, dict))]
    return [tool for found in lists if isinstance(found, list) for tool in found if isinstance(tool, dict)]


def parts(data, roles, last=True):
    """The texts of the inputs with one of these roles."""
    return [part["text"] for item in (data.get("input") if isinstance(data.get("input"), list) else [])[:None if last else -1]
            if isinstance(item, dict) and item.get("role") in roles and isinstance(item.get("content"), list)
            for part in item["content"] if isinstance(part, dict) and isinstance(part.get("text"), str)]


def exposure(data):
    """How a turn request offers the planted MCP server: as a namespace that declares its tool, or as a line in the
    developer's list of deferred namespaces. A mention anywhere else is no offer."""
    for tool in declared(data):
        inner = tool.get("tools") if isinstance(tool.get("tools"), list) else []
        if tool.get("type") == "namespace" and tool.get("name") == f"mcp__{SERVER}" and any(
                isinstance(each, dict) and each.get("name") == TOOL for each in inner):
            return "a tool"
    for part in parts(data, ("developer",)):
        listed = re.fullmatch(r"<tools>\nDeferred tool namespaces:\n(.*)</tools>\s*", part, re.S)
        if listed and re.search(rf"^- mcp__{SERVER}(?::.*)?$", listed[1], re.M):
            return "a deferred namespace"
    return None


def instructed(data):
    """Whether the planted global instruction is among the instructions of a turn request, before the prompt."""
    found = [data.get("instructions"), *parts(data, ("developer", "user"), last=False)]
    return "present" if any(isinstance(text, str) and RULE in text for text in found) else None


def verdict(events_check, run):
    """What the blind judge's check says of a run's events: `accept` or `discard`. Anything else is no verdict."""
    done = subprocess.run([sys.executable, "-c", events_check, str(run["events"])], capture_output=True, text=True,
                          timeout=60, env={"PATH": os.environ.get("PATH", "")})
    said = done.stdout.strip()
    if done.returncode or said not in ("accept", "discard"):
        raise Unknown(f"the judge's check of the events gave no verdict (exit {done.returncode}, printed {said[:40]!r}"
                      f"{', ' + done.stderr.strip().splitlines()[-1][:120] if done.stderr.strip() else ''})")
    return said


def rows(run):
    return ", ".join(f"{count} in {name}" for name, count in run["jobs"].items()) or "no memory database"


def counted(run):
    """A run's requests by kind, and each that this check does not know by its method and target."""
    kinds = [request["kind"] for request in run["requests"]]
    unknown = [f"{request['method']} {request['path']}" for request in run["requests"] if request["kind"] == "unknown"]
    return (f"{len(kinds)} requests ({kinds.count('turn')} of the turn, {kinds.count('memory')} of memory work, "
            f"{len(unknown)} that this check does not know{': ' + ', '.join(unknown) if unknown else ''})")


def show(value):
    return "nothing" if value is NOTHING else json.dumps(value)[:160]


def compare(control, switched, events_check):
    """What fails between a control turn and a turn with the two switches, and what to report of both."""
    failed, notes, left = [], [], {}
    arms = (("the control", control), ("the turn with the switches", switched))
    for name, run in arms:
        run["turns"] = [request for request in run["requests"] if request["kind"] == "turn"]
        notes.append(f"{name}: {counted(run)}; the planted memory in {sum(map(holds, run['requests']))}; "
                     f"threads {', '.join(map(str, run['modes'])) or 'none'}; "
                     f"rows in the memory databases after the turn: {rows(run)}")
        failed += [f"{name}: {request['why']}" for request in run["requests"] if request["kind"] == "unreadable"]
        if run["exit"] or not run["completed"]:
            failed.append(f"{name} did not complete (exit {run['exit']}; see {run['work'].name}/stderr.txt with --keep)")
        if not run["turns"]:
            failed.append(f"{name} sent no request of the turn")
    if failed:
        return failed, notes
    # The control must show everything that the switches are to remove or to keep. Without it nothing is told.
    if not any(map(holds, control["turns"])):
        failed.append("the control got no planted memory, so the check cannot tell what the switches keep out")
    if control["modes"] != ["enabled"]:
        failed.append(f"the control's thread is marked {control['modes']}, not enabled")
    if "memory" not in [request["kind"] for request in control["requests"]] and not sum(control["jobs"].values()):
        failed.append(f"the control shows no memory work that this check knows (no request marked `{MEMORY_WORK}`, "
                      "no row in a memory database), so the check cannot tell whether the switches stop it")
    if any(map(holds, switched["requests"])):
        failed.append("the planted memory reached a request with the switches")
    if switched["modes"] != ["disabled"]:
        failed.append(f"the thread with the switches is marked {switched['modes']}, not disabled")
    if sum(switched["jobs"].values()):
        failed.append(f"rows in the memory databases with the switches: {rows(switched)}")
    extra = [f"{request['method']} {request['path']}{' (memory work)' if request['kind'] == 'memory' else ''}"
             for request in switched["requests"] if request["kind"] in ("memory", "unknown")]
    if extra:
        failed.append(f"{len(extra)} requests with the switches are not the turn: {'; '.join(extra)}")
    first = [run["turns"][0]["data"] for _, run in arms]
    for label, shown in (("the global instruction", list(map(instructed, first))),
                         ("the MCP server", list(map(exposure, first)))):
        if not shown[0]:
            failed.append(f"the control does not show {label}, so the check cannot tell whether it survives")
        elif shown[0] != shown[1]:
            failed.append(f"{label}: {shown[0]} in the control, {shown[1] or 'absent'} with the switches")
        else:
            notes.append(f"{label}: {shown[0]} in both")
    search = [any(tool.get("type") == "web_search" for tool in declared(data)) for data in first]
    if search[0] and not search[1]:
        failed.append("web search: offered in the control, not with the switches")
    notes.append("web search: " + ("offered in both" if all(search) else "offered in the control, not with the switches"
                                   if search[0] else "not offered in the control, so nothing is told"))
    for name, run in arms:
        if len({canon(normal(run, request, {})) for request in run["turns"]}) > 1:
            failed.append(f"{name}: its {len(run['turns'])} requests of the turn differ from each other")
    # A part that only the control has and that holds the planted memory is memory text. The check cannot tell what
    # else one text holds, so it prints where the part begins and keeps all of it for reading. A message or a list
    # that went whole is no single text: each item of its lists could have stayed, so each must hold the memory.
    removed, others = [], 0
    for where, more, less in differences(*(normal(run, run["turns"][0], left) for _, run in arms)):
        gone = more is not NOTHING and (less is NOTHING or isinstance(more, str) and less == "")
        if gone and any(MEMORY in found for found in strings(more)):
            removed.append((where, more))
            beside = strangers(more)
            if beside:
                failed.append(f"{where} went with the switches with {len(beside)} items that hold no planted memory: "
                              + "; ".join(map(show, beside)))
        else:
            others += 1
            failed.append(f"the requests differ at {where}: the control has {show(more)}, the other has {show(less)}")
    if not removed:
        failed.append("the switches removed nothing that holds the planted memory from the turn request")
    (control["work"] / "removed.txt").write_text("".join(
        f"== {where}, as compared ==\n{more if isinstance(more, str) else json.dumps(more, indent=1)}\n"
        + "".join(f"== a text of it ==\n{found}\n" for found in ([] if isinstance(more, str) else texts(more)))
        for where, more in removed), encoding="utf-8")
    begins = "; ".join(repr((found.strip().splitlines() or [""])[0][:60]) for _, more in removed for found in texts(more)[:1])
    notes.append(f"removed with the switches: {len(removed)} parts that hold the planted memory, "
                 f"{sum(len(found) for _, more in removed for found in texts(more))} characters of text as compared, "
                 f"beginning {begins or 'nothing'}; kept in removed.txt with --keep")
    notes.append("the rest of the two requests: " + (f"{others} differences" if others else "the same"))
    notes.append("left out of the comparison: " + "; ".join(
        f"{kind} in {sum(places.values())} places{' (' + ', '.join(sorted(places)) + ')' if places else ''}"
        for kind, places in left.items()))
    if events_check:
        said = []
        for name, run in arms:
            try:
                said.append(verdict(events_check, run))
            except TROUBLE as cause:
                said.append(None)
                failed.append(f"{name}: {cause}")
            messages = [event.get("message") if event.get("type") == "error" else (event.get("item") or {}).get("message")
                        for event in run["said"]
                        if event.get("type") == "error" or (event.get("item") or {}).get("type") == "error"]
            notes += [f"an error among the events of {name}: {str(message)[:120]}" for message in messages]
        notes.append(f"the judge's check of the events: {said[0] or 'no verdict'} in the control, "
                     f"{said[1] or 'no verdict'} with the switches")
        if said == ["accept", "discard"]:
            failed.append("the judge's check of the events accepts the control and not the turn with the switches")
    return failed, notes


def newer_store(control, earlier):
    """Whether the control of a turn that asked for the newer store shows that store, by a database of its own. Only
    a control that completed, with every request read, can say that a release has none, and only by the fallback
    that is known: a database of the first store, and the memory planted in the newer folder in no request.
    `earlier` is what an earlier list of the same binary showed; another answer now is a fault."""
    newer = sorted(name for name in control["jobs"] if re.fullmatch(DATABASES["v2"], name))
    if newer:
        if earlier is False:
            raise Unknown(f"this turn left {', '.join(newer)}, and an earlier list of this binary showed no newer store")
        return True
    if control["exit"] or not control["completed"] or "turn" not in [request["kind"] for request in control["requests"]]:
        raise Unknown(f"the control did not complete (exit {control['exit']}), so nothing tells whether this release "
                      "has the newer store")
    if earlier:
        raise Unknown("no database of the newer store (memories_v2*.sqlite), and an earlier list of this binary showed one")
    unread = [request["why"] for request in control["requests"] if request["kind"] == "unreadable"]
    if unread:
        raise Unknown(f"the control: {unread[0]}, so nothing tells whether the memory of the newer folder stayed out")
    first = [name for name in control["jobs"] if re.fullmatch(DATABASES["v1"], name)]
    if not first or any(map(holds, control["requests"])):
        raise Unknown("no database of the newer store (memories_v2*.sqlite), and not the known fallback to the first "
                      f"store either: {rows(control)}; the memory planted in the newer folder is in "
                      f"{sum(map(holds, control['requests']))} requests")
    return False


def lists(family):
    """The three argument lists, each with its name, the folder that its turn runs in and its check of the events."""
    judge, events_check = documented(family / "shogun/improve/README.md")
    return {"shogun": ("Shogun's reviewer", written(family / "shogun/.claude/skills/shogun/shogun.py"), "project", None),
            "niten": ("Niten's reviewer", written(family / "niten/skills/niten/scripts/niten.py"), "project", None),
            "judge": ("the blind judge", judge, "empty", events_check)}


def named(asked, home):
    """The binary that the caller named, as an absolute path, and its version. A path stays that path; only a bare
    name is looked up."""
    binary = asked if os.sep in asked or os.altsep and os.altsep in asked else shutil.which(asked)
    if not binary:
        raise Unknown(f"no `{asked}` on PATH")
    binary = os.path.abspath(binary)  # each turn runs in a folder of its own, where a relative path leads elsewhere
    said = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=60,
                          env={"HOME": str(home), "CODEX_HOME": str(home), "PATH": os.environ.get("PATH", "")})
    if said.returncode or not said.stdout.strip():
        raise Unknown(f"`{binary} --version` gave no version (exit {said.returncode})")
    return binary, said.stdout.strip().splitlines()[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("codex", nargs="+", help="a Codex binary to ask: a path, or a name on PATH")
    parser.add_argument("--family", type=Path, default=HERE.parents[3], help="the folder with the shogun and niten clones")
    parser.add_argument("--keep", type=Path, help="keep every run's home, its events and a text of each request in this new folder")
    args = parser.parse_args()
    try:
        asked = lists(args.family.expanduser().resolve())
        controls = {key: without(argv, name) for key, (name, argv, _, _) in asked.items()}
        if args.keep:
            args.keep.mkdir(parents=True)  # a new folder, so that nothing of an earlier run is read
    except (Unknown, OSError, SyntaxError, ValueError) as cause:
        sys.exit(f"check.py: {cause}")
    wrong = 0
    with tempfile.TemporaryDirectory(prefix="codex-memory-") as temp:
        base = (args.keep or Path(temp)).resolve()
        for number, given in enumerate(args.codex):
            try:
                (base / f"{number}-version").mkdir()
                binary, release = named(given, base / f"{number}-version")
            except TROUBLE as cause:
                wrong += 1
                print(f"{given}: FAILED\n  FAILED: {cause}")
                continue
            for store in STORES:
                shown = None  # whether this binary has shown the newer store
                for key, (name, argv, cwd, events_check) in asked.items():
                    label, head = f"{number}-{store}-{key}", f"{release}, store {store}, {name}"
                    try:
                        control = turn(binary, controls[key], cwd, store, base / f"{label}-control")
                        if store != "v1":
                            shown = newer_store(control, shown)
                            if not shown:
                                print(f"{head}: no such store in this release\n  the control completed with "
                                      f"{counted(control)}, left {', '.join(control['jobs'])} and no "
                                      "memories_v2*.sqlite, and the memory planted in the newer folder is in no "
                                      "request")
                                continue
                        failed, notes = compare(control, turn(binary, argv, cwd, store, base / f"{label}-switches"),
                                                events_check)
                    except TROUBLE as cause:
                        failed, notes = [str(cause) or type(cause).__name__], []
                    except (TypeError, AttributeError, LookupError) as cause:
                        # Data of a form that no part of the check expected. The next comparison still runs.
                        failed, notes = [f"a request, an event or the home has a form that this check does not know "
                                         f"({type(cause).__name__}: {cause})"], []
                    wrong += bool(failed)
                    print(f"{head}: {'FAILED' if failed else 'ok'}")
                    for line in [*(f"FAILED: {reason}" for reason in failed), *notes]:
                        print(f"  {line}")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
