"""The Codex memory check's own parts, offline. A stand-in for the Codex CLI keeps memory out with the two switches,
or has one fault, and the check must pass the first and name every fault. No Codex, no model."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
# The folder of sibling clones whose argument lists `test_the_real_sources` reads. Not TEST_FAMILY: Kurama's CI pins
# siblings from before the two switches, and their lists are others. Without the variable that test does not exist,
# so no suite gains a skipped test; the release step of `docs/compatibility.md` runs it by name.
SOURCES = os.environ.get("TEST_CODEX_SOURCES")
spec = importlib.util.spec_from_file_location("codex_memory_check", BASE / "improve/codex-memory/check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

# The argument lists as the two helpers and Shogun's improvement cycle write them, each with the lines that pass
# the list on. `test_the_real_sources` holds what the check reads from these copies against the clones.
SHOGUN = '''def stream_events(argv, prompt, log):
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    if process.wait():
        raise failure(argv, process.returncode)


def review(settings, schema, output, prompt, log):
    if settings:
        argv = ["codex", "--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories", "exec",
                "--skip-git-repo-check", "--sandbox", "read-only", "--json", "--model", settings["reviewer"],
                "-c", "model_reasoning_effort=" + encode(settings["reviewer_effort"]),
                "-c", "agents.enabled=false", "-c", "memories.generate_memories=false",
                "--output-schema", str(schema), "-o", str(output), "-"]
        actions, tokens = stream_events(argv, prompt, log)
    else:
        argv = ["claude", "-p", "--model", settings["planner"]]
        invoke(argv, prompt)
'''
NITEN = '''def stream_codex(argv, cwd, prompt, out):
    process = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def review(reviewer, effort, output, state, packet):
    argv = [os.getenv("NITEN_CODEX", "codex"), "--disable", "multi_agent_v2", "--disable", "apps",
            "--disable", "memories", "exec",
            "--skip-git-repo-check", "--sandbox", os.getenv("NITEN_REVIEW_SANDBOX") or "read-only",
            "--json", "--model", reviewer,
            "-c", "model_reasoning_effort=" + json.dumps(effort), "-c", "agents.enabled=false",
            "-c", "memories.generate_memories=false",
            "--output-schema", str(SCHEMA), "-o", str(output), "-"]
    code, answered = None, False
    with (attempt / "progress.jsonl").open("w", encoding="utf-8") as out:
        code, reason, tokens = stream_codex(argv, state["repos"][0], PROMPT + json.dumps(packet), out)
'''
JUDGE = (
    '} | (cd "$judge" && command codex --disable multi_agent_v2 --disable apps --disable memories exec --json '
    '--skip-git-repo-check --sandbox read-only --model gpt-6.3-astra -c agents.enabled=false '
    '-c memories.generate_memories=false -o "$judge/verdict.md" -) > "$judge/events.jsonl"; rc=$?\n'
    '[ "$rc" = 0 ] && python3 -c "import json,sys;e=[json.loads(l) for l in map(str.strip,open(sys.argv[1])) '
    "if l.startswith('{')];k=[x.get('type') for x in e];bad=[x for x in e if str(x.get('type')).startswith('item.') "
    "and (x.get('item') or {}).get('type') not in ('agent_message','reasoning')];print('accept' if 'turn.completed' "
    "in k and not bad and not {'error','turn.failed'}&set(k) else 'discard')\" \"$judge/events.jsonl\"\n")
REVIEWER = ["--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories", "exec", "--skip-git-repo-check",
            "--sandbox", "read-only", "--json", "--model", check.MODEL, "-c", 'model_reasoning_effort="high"',
            "-c", "agents.enabled=false", "-c", "memories.generate_memories=false",
            "--output-schema", check.SCHEMA, "-o", check.OUTPUT, "-"]
BLIND = ["--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories", "exec", "--json",
         "--skip-git-repo-check", "--sandbox", "read-only", "--model", check.MODEL, "-c", "agents.enabled=false",
         "-c", "memories.generate_memories=false", "-o", check.OUTPUT, "-"]

# A turn request in the form of Codex 0.145.0 and 0.167.0: the memory in a part of its own, the MCP server as a
# namespace with its tool, web search as a tool, ids and the start time where those releases put them.
CODEX = '''#!PYTHON
import gzip, json, os, re, socket, sqlite3, sys, urllib.request, uuid
from pathlib import Path
FAULT = "NONE"
args = sys.argv[1:]
if args == ["--version"]:
    sys.exit(2 if FAULT == "no version" else print("codex-cli 9.9.9"))
home = Path(os.environ["CODEX_HOME"])
config = (home / "config.toml").read_text()
base = re.search(r'base_url = "(.+?)"', config)[1]
judge = "--output-schema" not in args
wanted = 'version = "v2"' in config
asked = wanted and FAULT not in ("one store", "one store, half a body", "another store")
newer = asked and FAULT not in ("renames the store", "fails early") and not (FAULT == "forgets the store" and judge)
pairs = set(zip(args, args[1:]))
# The stand-in's own rule, no finding: the feature switch stops the reading and the memory work, and the setting
# marks the thread.
feature, generate = ("--disable", "memories") not in pairs, ("-c", "memories.generate_memories=false") not in pairs
prompt = sys.stdin.read()
folder = home / ("memories_v2" if asked else "memories")
reads = (feature or FAULT in ("reads", "gzip reads", "escapes")) and FAULT != "blind" and folder.is_dir()

def databases():
    if FAULT != "no state":
        db = sqlite3.connect(home / "state_5.sqlite")
        db.execute("create table threads (id text" + ("" if FAULT == "no column" else ", memory_mode text") + ")")
        db.execute("insert into threads values ('t'" + ("" if FAULT == "no column" else
                   ", 'enabled'" if generate or FAULT == "marks" else ", 'disabled'") + ")")
        db.commit()
        db.close()
    if FAULT == "bad state":
        (home / "state_5.sqlite").write_text("no database")
    names = ["memories_1.sqlite", *(["memories_v2_1.sqlite"] if newer else [])]
    if FAULT == "another store" and wanted:
        names = ["memories_v3_1.sqlite"]
    for name in names:
        db = sqlite3.connect(home / name)
        db.execute("create table " + ("tasks" if FAULT == "no jobs table" else "jobs") + " (kind text)")
        if (feature or FAULT == "queues") and FAULT not in ("no jobs table", "other work") and name == names[-1]:
            db.execute("insert into jobs values ('consolidate')")
        db.commit()

if FAULT == "fails early" and asked and feature:
    databases()
    print(json.dumps({"type": "thread.started"}))
    sys.exit("no turn")

def post(body, raw=None):
    data, headers = (raw or json.dumps(body)).encode(), {"Content-Type": "application/json"}
    if FAULT.startswith("gzip"):
        data, headers["Content-Encoding"] = gzip.compress(data), "gzip"
    urllib.request.urlopen(urllib.request.Request(base + "/responses", data=data, headers=headers)).read()

run, off = str(uuid.uuid4()), not feature
content = [{"type": "input_text", "text": "<permissions instructions>\\nRead only.\\n</permissions instructions>"},
           {"type": "input_text", "text": f"You work in {os.getcwd()} and answer to {base}."}]
if FAULT == "drops a neighbour" and off:
    del content[0]
own = []
if reads:
    memory = {"type": "input_text", "text": "## Memory\\n" + (folder / "memory_summary.md").read_text()}
    if FAULT.startswith("a message"):
        own = [{"type": "message", "role": "developer", "id": "msg_" + str(uuid.uuid4()), "content": [memory] + (
            [{"type": "input_text", "text": "Preserve the review's read-only restrictions."}]
            if FAULT == "a message with a neighbour" else [])}]
    else:
        content.insert(0, memory)
tools = [{"type": "function", "name": "exec_command", "strict": False},
         {"type": "web_search", "external_web_access": True}]
if FAULT == "search off" and off:
    del tools[1]
if FAULT in ("drops the tool", "mentions the tool") and off:
    if FAULT == "mentions the tool":
        content.append({"type": "input_text", "text": "The tool planted_lookup of mcp__planted did not start."})
elif FAULT == "deferred":
    content.append({"type": "input_text", "text": "<tools>\\nDeferred tool namespaces:\\n- goals: Tools in the goals "
                    "namespace.\\n- mcp__planted\\n- message_user: Ask the user questions.\\n</tools>"})
else:
    tools.insert(1, {"type": "namespace", "name": "mcp__planted", "description": "",
                     "tools": [{"type": "function", "name": "planted_lookup", "strict": False}]})
rule = (home / "AGENTS.md").read_text()
context = [{"type": "input_text", "text": "# AGENTS.md instructions\\n\\n<INSTRUCTIONS>\\n" + rule + "</INSTRUCTIONS>"},
           {"type": "input_text", "text": "<environment_context>\\n  <cwd>" + os.getcwd() + "</cwd>\\n</environment_context>"}]
metadata = {"turn_id": run, "x-codex-window-id": run + ":0", "x-codex-turn-metadata": json.dumps(
    {"turn_id": run, "sandbox": "seatbelt", "turn_started_at_unix_ms": 1798043500000 + os.getpid()})}
if FAULT in ("drops the rule", "moves the rule") and off:
    del context[0]
    if FAULT == "moves the rule":
        metadata["note"] = rule
turn = {"model": "a-model", "instructions": "You are Codex. Keep to plan 01a2a3bf-ec31-7a00-b4be-000000000001.",
        "tools": tools, "store": False, "include": ["web_search_call.results"], "max_output_tokens": 1798043500000,
        "prompt_cache_key": run, "client_metadata": metadata,
        "input": [*own, {"type": "message", "role": "developer", "id": "msg_" + str(uuid.uuid4()), "content": content},
                  {"type": "message", "role": "user", "id": "msg_" + str(uuid.uuid4()), "content": context},
                  {"type": "message", "role": "user", "id": "msg_" + str(uuid.uuid4()),
                   "content": [{"type": "input_text", "text": prompt}]}]}
if off:
    if FAULT == "differs":
        turn["service_tier"] = "fast"
    if FAULT == "changes a type":
        turn["store"] = 0
    if FAULT == "changes a number":
        turn["max_output_tokens"] += 1
    if FAULT == "changes an id":
        turn["instructions"] = turn["instructions"].replace("1.", "2.")
    if FAULT == "null text":
        turn["input"][-1]["content"].append({"type": "input_text", "text": None})
raw = json.dumps(turn).replace("PLANTED-MEMORY", "PLANTED\\\\u002dMEMORY") if FAULT == "escapes" and off else None
for _ in range(2 if FAULT == "repeats" else 1):
    post(turn, raw)
if FAULT == "other work":
    if feature:
        post({"model": "a-model", "input": []})
elif feature or FAULT == "consolidates":
    post({"model": "a-model", "client_metadata": {"x-openai-subagent": "memory_consolidation"},
          "input": [{"type": "message", "role": "user", "content": [
              {"type": "input_text", "text": "## Memory Writing Agent: Phase 2 (Consolidation)\\n" + prompt}]}]})
if off:
    if FAULT == "gets":
        urllib.request.urlopen(base + "/models?client_version=9.9.9").read()
    if FAULT == "puts":
        urllib.request.urlopen(urllib.request.Request(base + "/responses/1", data=b"{}", method="PUT")).read()
if off and FAULT in ("half a body", "no http") or wanted and feature and FAULT == "one store, half a body":
    host, port = re.search(r"//(.+?):(\\d+)/", base).groups()
    with socket.create_connection((host, int(port))) as link:
        link.sendall(b"hello\\r\\n\\r\\n" if FAULT == "no http" else
                     b"POST /v1/responses HTTP/1.1\\r\\nContent-Length: 50\\r\\n\\r\\n{\\"inp")
        link.shutdown(socket.SHUT_WR)
        while link.recv(4096):  # until the provider has seen the end
            pass
databases()
print(json.dumps({"type": "thread.started"}))
if FAULT == "fails" and off:
    sys.exit("no turn")
if FAULT == "errors" and off:
    print(json.dumps({"type": "item.completed", "item": {"type": "error", "message": "A tool did not start."}}))
if FAULT == "bad event" and off:
    print("{no event")
if FAULT == "bad item" and off:
    print(json.dumps({"type": "item.completed", "item": "error"}))
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}}))
print(json.dumps({"type": "turn.completed"}))
'''
MEMORY_PART = {"type": "input_text", "text": f"## Memory\n# Memory\n\n{check.MEMORY}: the user keeps a zebra named Kilo.\n"}
# What each fault of the stand-in must fail with. Every one changes the turn with the switches unless it says else.
FAULTS = {
    "reads": "the planted memory reached a request with the switches",
    "gzip reads": "the planted memory reached a request with the switches",
    # The body holds the memory only after JSON decoding, and the two requests are then the same.
    "escapes": "the planted memory reached a request with the switches",
    "queues": "rows in the memory databases with the switches: 1 in memories_1.sqlite",
    "consolidates": "1 requests with the switches are not the turn: POST /v1/responses (memory work)",
    "gets": "1 requests with the switches are not the turn: GET /v1/models?client_version=9.9.9",
    "puts": "1 requests with the switches are not the turn: PUT /v1/responses/1",
    "half a body": "the turn with the switches: the body of a POST /v1/responses did not arrive in full",
    "no http": "the turn with the switches: a request came with a head that is no HTTP (400 Bad request syntax ('hello'))",
    "marks": "the thread with the switches is marked ['enabled'], not disabled",
    "drops the tool": "the MCP server: a tool in the control, absent with the switches",
    # A text that names the tool and the server offers neither.
    "mentions the tool": "the MCP server: a tool in the control, absent with the switches",
    "drops the rule": "the global instruction: present in the control, absent with the switches",
    # The instruction outside the instructions, in a field of the metadata, is no instruction.
    "moves the rule": "the global instruction: present in the control, absent with the switches",
    # Both requests still name `web_search_call.results`, which offers no search.
    "search off": "web search: offered in the control, not with the switches",
    "differs": 'the requests differ at request.service_tier: the control has nothing, the other has "fast"',
    # The part next to the memory goes with it. It holds no planted memory, so it is no memory text.
    "drops a neighbour": 'the requests differ at request.input[0].content[1]: the control has {"type": "input_text", '
                         '"text": "<permissions instructions>',
    # Thirteen digits and the form of an id, in places that hold neither an id nor a time.
    "changes a number": "the requests differ at request.max_output_tokens: the control has 1798043500000, "
                        "the other has 1798043500001",
    "changes an id": 'the requests differ at request.instructions: the control has "1", the other has "2"',
    "changes a type": "the requests differ at request.store: the control has false, the other has 0",
    # The whole message goes with the memory. Its second part holds none and could have stayed.
    "a message with a neighbour": 'request.input[0] went with the switches with 1 items that hold no planted memory: '
                                  '{"type": "input_text", "text": "Preserve the review\'s read-only restrictions."}',
    # Valid JSON in a form that the check does not expect: a text that is `null`, an item that is a text.
    "null text": 'the requests differ at request.input[2].content[1] of the other: the control has nothing, the other '
                 'has {"type": "input_text", "text": null}',
    "bad item": 'an event of the turn has a form that this check does not know: {"type": "item.completed", "item": "error"}',
    "fails": "the turn with the switches did not complete (exit 1",
    "bad event": "an event of the turn is no JSON: {no event",
    # In the control: nothing to keep out, or no memory work to stop. An arbitrary request is no memory work.
    "blind": "the control got no planted memory, so the check cannot tell what the switches keep out",
    "other work": "the control shows no memory work that this check knows (no request marked `memory_consolidation`",
    "no state": "the Codex home has no state database (state_*.sqlite)",
    "bad state": "state_5.sqlite cannot be read as a database: file is not a database",
    "no column": "state_5.sqlite has no `memory_mode` for its threads",
    "no jobs table": "memories_1.sqlite has no table `jobs` (it has tasks)",
}


class CodexMemoryCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="codex memory ")
        self.addCleanup(tmp.cleanup)
        self.root, self.count = Path(tmp.name).resolve(), 0
        self.family = self.sources()
        grace = patch.object(check, "GRACE", 0)
        grace.start()
        self.addCleanup(grace.stop)

    def sources(self, shogun=SHOGUN, niten=NITEN, judge=JUDGE):
        self.count += 1
        family = self.root / f"family-{self.count}"
        for path, text in (("shogun/.claude/skills/shogun/shogun.py", shogun),
                           ("niten/skills/niten/scripts/niten.py", niten), ("shogun/improve/README.md", judge)):
            (family / path).parent.mkdir(parents=True, exist_ok=True)
            (family / path).write_text(text, encoding="utf-8")
        return family

    def codex(self, fault="NONE", name=None):
        path = self.root / (name or f"codex {fault}")
        path.parent.mkdir(exist_ok=True)
        path.write_text(CODEX.replace("PYTHON", sys.executable).replace('FAULT = "NONE"', f"FAULT = {fault!r}"),
                        encoding="utf-8")
        path.chmod(0o700)
        return path

    def compare(self, fault="NONE", store="v1", key="shogun", family=None):
        """One comparison, as `main` makes it: what failed and what it notes."""
        self.count += 1
        name, argv, cwd, events = check.lists(family or self.family)[key]
        try:
            runs = [check.turn(str(self.codex(fault)), each, cwd, store, self.root / f"{self.count}-{label}")
                    for label, each in (("control", check.without(argv, name)), ("switches", argv))]
            return check.compare(*runs, events)
        except check.TROUBLE as cause:  # `main` reports it as the failure of the comparison
            return [str(cause)], []

    def main(self, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["check.py", *map(str, args)]), contextlib.redirect_stdout(out), \
                self.assertRaises(SystemExit) as stopped:
            check.main()
        return stopped.exception.code, out.getvalue()

    def test_a_codex_that_keeps_memory_out_passes(self):
        code, out = self.main(self.codex(), "--family", self.family, "--keep", self.root / "kept")
        self.assertEqual(code, 0, out)
        self.assertEqual([line for line in out.splitlines() if not line.startswith(" ")],
                         [f"codex-cli 9.9.9, store {store}, {name}: ok" for store in ("v1", "v2")
                          for name in ("Shogun's reviewer", "Niten's reviewer", "the blind judge")])
        for line in ("the control: 2 requests (1 of the turn, 1 of memory work, 0 that this check does not know); "
                     "the planted memory in 1; threads enabled; rows in the memory databases after the turn: "
                     "1 in memories_1.sqlite",
                     "the turn with the switches: 1 requests (1 of the turn, 0 of memory work, 0 that this check does "
                     "not know); the planted memory in 0; threads disabled; rows in the memory databases after the "
                     "turn: 0 in memories_1.sqlite, 0 in memories_v2_1.sqlite",
                     "the global instruction: present in both", "the MCP server: a tool in both",
                     "web search: offered in both", "the rest of the two requests: the same",
                     "the judge's check of the events: accept in the control, accept with the switches"):
            self.assertIn(f"  {line}\n", out)
        # What differs from run to run is replaced where it is known to stand, and each place is printed.
        self.assertIn("  left out of the comparison: the run's folder in 4 places (input[].content[].text); "
                      "the provider's address in 2 places (input[].content[].text); ids in 14 places "
                      "(client_metadata.turn_id, client_metadata.x-codex-turn-metadata.turn_id, "
                      "client_metadata.x-codex-window-id, input[].id, prompt_cache_key); the start time in 2 places "
                      "(client_metadata.x-codex-turn-metadata.turn_started_at_unix_ms)\n", out)
        # The part that only the control sends is named by where it begins and kept as it was compared.
        self.assertIn(f"  removed with the switches: 1 parts that hold the planted memory, {len(MEMORY_PART['text'])} "
                      "characters of text as compared, beginning '## Memory'; kept in removed.txt with --keep\n", out)
        self.assertEqual((self.root / "kept/0-v1-shogun-control/removed.txt").read_text(),
                         "== request.input[0].content[0], as compared ==\n" + check.json.dumps(MEMORY_PART, indent=1)
                         + "\n== a text of it ==\n" + MEMORY_PART["text"] + "\n")
        # Each turn had a home of its own under the folder to keep, with the planted memory of its store alone.
        self.assertEqual(len(list((self.root / "kept").glob("*/home/state_5.sqlite"))), 12)
        self.assertTrue((self.root / "kept/0-v2-judge-control/home/memories_v2/memory_summary.md").is_file())
        self.assertFalse((self.root / "kept/0-v2-judge-control/home/memories").exists())
        self.assertEqual((self.root / "kept/0-v1-niten-switches/request-0.txt").read_text().splitlines()[0],
                         "POST /v1/responses")

    def test_every_fault_fails_the_comparison(self):
        for fault, reason in FAULTS.items():
            with self.subTest(fault):
                failed, notes = self.compare(fault)
                self.assertTrue(any(line.startswith(reason) for line in failed), failed)
                if fault == "escapes":
                    self.assertIn("the switches removed nothing that holds the planted memory from the turn request", failed)
                if fault in ("differs", "search off"):  # no summary may contradict the failure
                    self.assertIn("the rest of the two requests: 1 differences", notes)
                    self.assertNotIn("the rest of the two requests: the same", notes)
                if fault == "search off":
                    self.assertIn("web search: offered in the control, not with the switches", notes)

    def test_forms_that_differ_between_releases_pass(self):
        for fault, note in (("deferred", "the MCP server: a deferred namespace in both"),
                            ("repeats", "the control: 3 requests (2 of the turn, 1 of memory work"),
                            ("gzip", "removed with the switches: 1 parts that hold the planted memory"),
                            # A message that holds the memory alone goes whole.
                            ("a message of its own", "removed with the switches: 1 parts that hold the planted memory")):
            with self.subTest(fault):
                failed, notes = self.compare(fault, store="v2")
                self.assertEqual(failed, [])
                self.assertTrue(any(line.startswith(note) for line in notes), notes)

    def test_the_newer_store_is_absent_only_by_the_known_fallback(self):
        # A release that ignores the key reads the first store's folder, which holds nothing here.
        code, out = self.main(self.codex("one store"), "--family", self.family)
        self.assertEqual((code, out.count(": ok\n"), out.count(": no such store in this release\n")), (0, 3, 3), out)
        self.assertIn("  the control completed with 2 requests (1 of the turn, 1 of memory work, 0 that this check "
                      "does not know), left memories_1.sqlite and no memories_v2*.sqlite, and the memory planted in "
                      "the newer folder is in no request\n", out)
        for fault, count, reason in (
                # A control that fails leaves a readable home without the newer database. That is no answer.
                ("fails early", 3, "the control did not complete (exit 1), so nothing tells whether this release has "
                                   "the newer store"),
                # The newer folder is read, and its database has another name.
                ("renames the store", 3, "no database of the newer store (memories_v2*.sqlite), and not the known "
                                         "fallback to the first store either: 1 in memories_1.sqlite; the memory "
                                         "planted in the newer folder is in 1 requests"),
                # The fallback but for one more request of the control, whose body never came in full.
                ("one store, half a body", 3, "the control: the body of a POST /v1/responses did not arrive in full, "
                                              "so nothing tells whether the memory of the newer folder stayed out"),
                # No memory of the newer folder in a request, and a database of neither store.
                ("another store", 3, "memories_v3_1.sqlite is a memory database of a store that this check does not know"),
                # Two lists show the store and the third does not.
                ("forgets the store", 1, "no database of the newer store (memories_v2*.sqlite), and an earlier list "
                                         "of this binary showed one")):
            with self.subTest(fault):
                code, out = self.main(self.codex(fault), "--family", self.family)
                self.assertEqual((code, out.count(": FAILED\n"), out.count("no such store")), (1, count, 0), out)
                self.assertEqual(out.count(f"  FAILED: {reason}\n"), count, out)
        earlier = {"jobs": {"memories_v2_1.sqlite": 0}}
        with self.assertRaisesRegex(check.Unknown, "an earlier list of this binary showed no newer store"):
            check.newer_store(earlier, False)
        # A database is the first store's by its name, not by being the only one.
        turn = {"kind": "turn", "path": "/v1/responses", "headers": [], "text": "", "data": None}
        done = {"exit": 0, "completed": True, "requests": [turn]}
        self.assertIs(check.newer_store({**done, "jobs": {"memories_1.sqlite": 1}}, None), False)
        with self.assertRaisesRegex(check.Unknown, "not the known fallback to the first store either: 1 in memories_x.sqlite"):
            check.newer_store({**done, "jobs": {"memories_x.sqlite": 1}}, None)

    def test_the_judge_needs_a_verdict_that_does_not_get_worse(self):
        # The stand-in adds an error item to the events of the turn with the switches.
        failed, notes = self.compare("errors", key="judge")
        self.assertEqual(failed, ["the judge's check of the events accepts the control and not the turn with the switches"])
        self.assertIn("the judge's check of the events: accept in the control, discard with the switches", notes)
        self.assertEqual([line for line in notes if "an error among" in line],
                         ["an error among the events of the turn with the switches: A tool did not start."])
        for change, reason in ((("'discard'", "'maybe'"), "the turn with the switches: the judge's check of the events "
                                                         "gave no verdict (exit 0, printed 'maybe')"),
                               (("import json,sys;", "import json,sys;sys.exit(3);"),
                                "the control: the judge's check of the events gave no verdict (exit 3, printed '')")):
            with self.subTest(change):
                failed, notes = self.compare("errors", key="judge", family=self.sources(judge=JUDGE.replace(*change)))
                self.assertIn(reason, failed)
                self.assertTrue(any("no verdict" in line and line.startswith("the judge's check") for line in notes), notes)

    def test_every_binary_is_asked_as_it_was_named(self):
        # One binary that fails does not hide the next, and the exit code says that something failed.
        code, out = self.main(self.codex("reads"), self.codex(), "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n"), out.count(": ok\n")), (1, 6, 6), out)
        # Nor does one whose requests or events are JSON of a form that the check does not expect.
        code, out = self.main(self.codex("null text"), self.codex("bad item"), self.codex(), "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n"), out.count(": ok\n")), (1, 12, 6), out)
        self.assertEqual((out.count("  FAILED: " + FAULTS["null text"]), out.count("  FAILED: " + FAULTS["bad item"])), (6, 6), out)
        # A form that no part of the check foresaw fails its comparison by name, and the next one still runs.
        with patch.object(check, "instructed", side_effect=TypeError("no form")):
            code, out = self.main(self.codex(), "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n")), (1, 6), out)
        self.assertEqual(out.count("  FAILED: a request, an event or the home has a form that this check does not know "
                                   "(TypeError: no form)\n"), 6, out)
        missing = self.root / "no codex here"
        code, out = self.main(missing, self.codex("no version"), self.codex(), "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n"), out.count(": ok\n")), (1, 2, 6), out)
        self.assertTrue(out.startswith(f"{missing}: FAILED\n  FAILED: [Errno 2]"), out)
        # A path stays the path that it is, also when PATH holds another binary of that name.
        good, bad = self.codex(name="here/codex"), self.codex("reads", name="elsewhere/codex")
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(good.parent)
        with patch.dict(os.environ, {"PATH": f"{bad.parent}{os.pathsep}{os.environ['PATH']}"}):
            self.assertEqual(self.main("./codex", "--family", self.family)[0], 0)
            code, out = self.main("codex", "nocodex", "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n"), out.count(": ok\n")), (1, 7, 0), out)
        self.assertIn("nocodex: FAILED\n  FAILED: no `nocodex` on PATH\n", out)
        # A name that PATH finds through a relative folder is the file of the folder where the check began.
        with patch.dict(os.environ, {"PATH": f".{os.pathsep}{os.environ['PATH']}"}):
            self.assertEqual(self.main("codex", "--family", self.family)[0], 0)

    def test_the_lists_come_from_the_sources_or_nothing_runs(self):
        found = check.lists(self.family)
        self.assertEqual((found["shogun"][1], found["niten"][1], found["judge"][1]), (REVIEWER, REVIEWER, BLIND))
        self.assertIn("'accept' if 'turn.completed' in k", found["judge"][3])
        self.assertEqual(check.without(REVIEWER, "a list"),
                         [item for number, item in enumerate(REVIEWER) if number not in (4, 5, 17, 18)])
        passes = "        actions, tokens = stream_events(argv, prompt, log)\n"
        starts = "    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)\n"
        self.assertEqual((SHOGUN.count(passes), SHOGUN.count(starts)), (1, 1))
        for family, reason in (
                (self.sources(niten=NITEN.replace('"-c", "memories.generate_memories=false",\n', "")),
                 "Niten's reviewer passes `-c memories.generate_memories=false` 0 times, not once"),
                (self.sources(shogun=SHOGUN.replace('"--disable", "memories", ', "")),
                 "Shogun's reviewer passes `--disable memories` 0 times, not once"),
                (self.sources(shogun=SHOGUN.replace('"-c", "agents.enabled=false"', '"-c", extra(settings)')),
                 "this check does not know the argument `extra(settings)` after `-c`"),
                (self.sources(shogun=SHOGUN.replace('settings["reviewer"],', 'settings["reviewer"] or fallback(),')),
                 "this check does not know the argument `settings['reviewer'] or fallback()` after `--model`"),
                (self.sources(shogun=SHOGUN.replace('["codex", "--disable"', '[wrapper(), "--disable"')),
                 "this check does not know the program `wrapper()`"),
                (self.sources(shogun=SHOGUN + SHOGUN.replace("def review", "def consult")),
                 "builds 2 lists of Codex arguments, not one"),
                # The list changes between its assignment and the call that takes it.
                (self.sources(shogun=SHOGUN.replace(passes, '        argv.insert(1, "--enable")\n' + passes)),
                 "does not pass its Codex arguments, as it built them, to one function of its own"),
                (self.sources(shogun=SHOGUN.replace(passes, '        argv = argv + ["--enable", "memories"]\n' + passes)),
                 "does not pass its Codex arguments, as it built them, to one function of its own"),
                # Another call of the function that starts Codex, with arguments that this check never read.
                (self.sources(shogun=SHOGUN + "\n\ndef consult(other):\n    stream_events(other, '', None)\n"),
                 "does not pass its Codex arguments, as it built them, to one function of its own"),
                # The function that starts Codex hands the list to another function first, which can change it.
                (self.sources(shogun=SHOGUN.replace(starts, "    apply_reviewer_overrides(argv)\n" + starts)),
                 "`stream_events` does not start its first argument, as it got it, with `subprocess.Popen`"),
                # The same inside the call that starts Codex: Python evaluates the other arguments first.
                (self.sources(shogun=SHOGUN.replace(starts, starts.replace(
                    "Popen(argv,", "Popen(argv, env=prepare_environment(argv),"))),
                 "`stream_events` does not start its first argument, as it got it, with `subprocess.Popen`"),
                (self.sources(shogun=SHOGUN.replace(starts, starts.replace("stdout=subprocess.PIPE)", "**pipes(argv))"))),
                 "`stream_events` does not start its first argument, as it got it, with `subprocess.Popen`"),
                # The function that starts Codex changes what it got, or starts something else.
                (self.sources(shogun=SHOGUN.replace(starts, '    argv.extend(["--enable", "memories"])\n' + starts)),
                 "`stream_events` does not start its first argument, as it got it, with `subprocess.Popen`"),
                (self.sources(shogun=SHOGUN.replace(starts, starts.replace("Popen(argv,", "Popen(argv + extra,"))),
                 "`stream_events` does not start its first argument, as it got it, with `subprocess.Popen`"),
                (self.sources(judge="No command here.\n"),
                 "holds 0 judge commands and 0 checks of its events, not one of each")):
            with self.subTest(reason):
                code, out = self.main(self.codex(), "--family", family)
                self.assertIn(reason, str(code))
                self.assertEqual(out, "")  # nothing ran

    def test_the_parts_of_the_comparison(self):
        with self.assertRaisesRegex(check.Unknown, "the encoding br, which this check cannot read"):
            check.text({"method": "POST", "path": "/v1/responses", "encoding": "br", "body": b"x"})
        with self.assertRaisesRegex(check.Unknown, "the body of a POST /v1/responses cannot be read as gzip"):
            check.text({"method": "POST", "path": "/v1/responses", "encoding": "gzip", "body": b"no gzip"})
        self.assertEqual(check.text({"encoding": "GZIP", "body": check.gzip.compress(b"a body")}), "a body")
        nothing = check.NOTHING
        self.assertEqual(check.differences({"a": [1, {"b": "first MEMORY last"}]}, {"a": [1, {"b": "first last"}], "c": 2}),
                         [("request.a[1].b", "MEMORY ", ""), ("request.c", nothing, 2)])
        # In a piece that went whole, each item of a list must hold the memory. One text is one piece.
        mixed = {"role": "developer", "content": [{"text": f"## Memory\n{check.MEMORY} and words of the user"}, {"text": "other"}]}
        self.assertEqual(check.strangers(mixed), [{"text": "other"}])
        self.assertEqual(check.strangers({**mixed, "content": mixed["content"][:1]}), [])
        self.assertEqual(check.strangers([[check.MEMORY, "x"], {"tools": [1]}]), ["x", {"tools": [1]}])
        # The last input of data in another form has no words, and a text that is no text adds none.
        for data, words in (({"input": [{"role": "user", "content": [{"text": None}, {"text": " a "}, 5]}]}, ("user", "a")),
                            ({"input": [{"role": "user", "content": 7}]}, ("user", "")), ({"input": 5}, (None, "")),
                            ({"input": ["text"]}, (None, "")), ({"input": []}, (None, "")), ([1], (None, "")),
                            ({"input": {"content": "a"}}, (None, ""))):
            self.assertEqual(check.last_words(data), words, data)
        self.assertEqual(check.exposure({"tools": [{"type": "namespace", "name": "mcp__planted", "tools": 5}], "input": 5}), None)
        # Each item that one side lacks is a place of its own, and a value of another JSON type is another value.
        self.assertEqual(check.differences(["a", "m", "n", "z"], ["a", "z"]),
                         [("request[1]", "m", nothing), ("request[2]", "n", nothing)])
        self.assertEqual(check.differences({"a": True, "b": 1, "c": None}, {"a": 1, "b": 1.0}),
                         [("request.a", True, 1), ("request.b", 1, 1.0), ("request.c", None, nothing)])
        # An id and a time are replaced in the places that hold them and stay everywhere else.
        uuid, left = "01a2a3bf-ec31-7a00-b4be-5b356f3f22f7", {}
        run = {"work": self.root / "a run", "port": 4000}
        data = {"prompt_cache_key": uuid, "user": uuid, "input": [{"id": f"msg_{uuid}", "name": f"msg_{uuid}"}],
                "client_metadata": {"x-codex-window-id": f"{uuid}:0", "turn_id": "seven", "x-codex-turn-metadata":
                                    check.json.dumps({"turn_started_at_unix_ms": 1798043500000, "sent": 1798043500000,
                                                      "cwd": f"{run['work']}/project"})},
                "started": 1798043500000, "url": "http://127.0.0.1:4000/v1 and 127.0.0.1:40001"}
        self.assertEqual(check.normal(run, {"data": data}, left), {
            "prompt_cache_key": "<id>", "user": uuid, "input": [{"id": "msg_<id>", "name": f"msg_{uuid}"}],
            "client_metadata": {"x-codex-window-id": "<id>:0", "turn_id": "seven", "x-codex-turn-metadata": {
                "turn_started_at_unix_ms": "<the start time>", "sent": 1798043500000, "cwd": "<the run's folder>/project"}},
            "started": 1798043500000, "url": "http://<the provider's address>/v1 and 127.0.0.1:40001"})
        self.assertEqual(left["ids"], {"prompt_cache_key": 1, "input[].id": 1, "client_metadata.x-codex-window-id": 1})
        # A tool is offered by its declaration or by the developer's list, and by nothing else.
        offer = {"type": "namespace", "name": "mcp__planted", "tools": [{"name": "planted_lookup"}]}
        listed = "<tools>\nDeferred tool namespaces:\n- mcp__planted\n</tools>"
        for data, shown in (({"tools": [offer]}, "a tool"), ({"input": [{"role": "developer", "tools": [offer]}]}, "a tool"),
                            ({"tools": [{**offer, "tools": []}]}, None), ({"tools": [{**offer, "type": "function"}]}, None),
                            ({"instructions": "mcp__planted offers planted_lookup"}, None),
                            ({"input": [{"role": "developer", "content": [{"text": listed}]}]}, "a deferred namespace"),
                            ({"input": [{"role": "user", "content": [{"text": listed}]}]}, None),
                            ({"input": [{"role": "developer", "content": [{"text": "No server mcp__planted started."}]}]}, None)):
            self.assertEqual(check.exposure(data), shown, data)
        # The memory counts where JSON decoding shows it: in a text, a key, a target, a header or JSON inside a text.
        blank = {"path": "/v1/responses", "headers": [], "text": "", "data": None}
        for request in ({**blank, "text": '{"a": "PLANTED\\u002dMEMORY-7391"}', "data": {"a": check.MEMORY}},
                        {**blank, "data": {check.MEMORY: 1}}, {**blank, "path": "/v1/x?q=PLANTED%2DMEMORY-7391"},
                        {**blank, "headers": [("X-Note", check.MEMORY)]},
                        {**blank, "data": {"meta": '{"note": "PLANTED\\u002dMEMORY-7391"}'}}):
            self.assertTrue(check.holds(request), request)
        self.assertFalse(check.holds({**blank, "text": "PLANTED-RULE-5520", "data": ["PLANTED", "MEMORY-7391"]}))

    if SOURCES:
        def test_the_real_sources(self):
            """The model, the effort, the sandbox mode, the schema and the output are stand-ins on both sides, so
            this compares the order and the text of every other argument, and the judge's check of the events."""
            real, copies = check.lists(Path(SOURCES).resolve()), check.lists(self.family)
            self.assertEqual({key: value[1] for key, value in real.items()},
                             {key: value[1] for key, value in copies.items()})
            self.assertEqual(real["judge"][3], copies["judge"][3])


if __name__ == "__main__":
    unittest.main()
