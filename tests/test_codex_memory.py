"""The Codex memory check's own parts, offline. A stand-in for the Codex CLI does what the real one was seen to do
with the two switches, or has one fault, and the check must pass the first and name every fault. No Codex, no model."""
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
FAMILY = os.environ.get("TEST_FAMILY")
spec = importlib.util.spec_from_file_location("codex_memory_check", BASE / "improve/codex-memory/check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

# The argument lists as the two helpers and Shogun's improvement cycle write them. `test_the_real_sources` holds
# these copies against the clones.
SHOGUN = '''def review(settings, schema, output):
    argv = ["codex", "--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories", "exec",
            "--skip-git-repo-check", "--sandbox", "read-only", "--json", "--model", settings["reviewer"],
            "-c", "model_reasoning_effort=" + encode(settings["reviewer_effort"]),
            "-c", "agents.enabled=false", "-c", "memories.generate_memories=false",
            "--output-schema", str(schema), "-o", str(output), "-"]
'''
NITEN = '''def review(reviewer, effort, output):
    argv = [os.getenv("NITEN_CODEX", "codex"), "--disable", "multi_agent_v2", "--disable", "apps",
            "--disable", "memories", "exec",
            "--skip-git-repo-check", "--sandbox", os.getenv("NITEN_REVIEW_SANDBOX") or "read-only",
            "--json", "--model", reviewer,
            "-c", "model_reasoning_effort=" + json.dumps(effort), "-c", "agents.enabled=false",
            "-c", "memories.generate_memories=false",
            "--output-schema", str(SCHEMA), "-o", str(output), "-"]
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

CODEX = '''#!PYTHON
import gzip, json, os, re, sqlite3, sys, urllib.request
from pathlib import Path
FAULT = "NONE"
args = sys.argv[1:]
if args == ["--version"]:
    sys.exit(print("codex-cli 9.9.9"))
home = Path(os.environ["CODEX_HOME"])
config = (home / "config.toml").read_text()
base = re.search(r'base_url = "(.+?)"', config)[1]
newer = 'version = "v2"' in config and FAULT != "one store"
pairs = set(zip(args, args[1:]))
# As seen in the real CLI: the feature switch stops the reading and the memory work, the setting marks the thread.
feature, generate = ("--disable", "memories") not in pairs, ("-c", "memories.generate_memories=false") not in pairs
prompt = sys.stdin.read()
folder = home / ("memories_v2" if newer else "memories")
reads = (feature or FAULT in ("reads", "gzip reads")) and FAULT != "blind" and folder.is_dir()

def post(body):
    data, headers = json.dumps(body).encode(), {"Content-Type": "application/json"}
    if FAULT.startswith("gzip"):
        data, headers["Content-Encoding"] = gzip.compress(data), "gzip"
    urllib.request.urlopen(urllib.request.Request(base + "/responses", data=data, headers=headers)).read()

developer = f"You work in {os.getcwd()} and answer to {base} since 2026-12-23T17:00:00Z."
if reads:
    developer += "\\n## Memory\\n" + (folder / "memory_summary.md").read_text()
tools = [{"type": "web_search"}]
if feature or FAULT != "drops the tool":
    if FAULT == "deferred":
        developer += "\\n<tools> Deferred tool namespaces: - mcp__planted </tools>"
    else:
        tools.append({"type": "function", "name": "mcp__planted__planted_lookup"})
rule = (home / "AGENTS.md").read_text() if feature or FAULT != "drops the rule" else ""
turn = {"model": "a-model", "instructions": "You are Codex.\\n" + rule, "tools": tools,
        "prompt_cache_key": "01a2a3bf-ec31-7a00-b4be-%012x" % os.getpid(),
        "client_metadata": {"turn_started_at_unix_ms": 1798043500000 + os.getpid()},
        "input": [{"type": "message", "role": "developer", "content": [{"type": "input_text", "text": developer}]},
                  {"type": "message", "role": "user", "content": [{"type": "input_text", "text": prompt}]}]}
if FAULT == "differs" and not feature:
    turn["store"] = True
for _ in range(2 if FAULT == "repeats" else 1):
    post(turn)
if feature or FAULT == "consolidates":
    post({"model": "a-model", "input": [{"type": "message", "role": "user", "content": [
        {"type": "input_text", "text": "## Memory Writing Agent: Phase 2 (Consolidation)\\n" + prompt}]}]})
if FAULT != "no state":
    db = sqlite3.connect(home / "state_5.sqlite")
    db.execute("create table threads (id text" + ("" if FAULT == "no column" else ", memory_mode text") + ")")
    db.execute("insert into threads values ('t'" + ("" if FAULT == "no column" else
               ", 'enabled'" if generate or FAULT == "marks" else ", 'disabled'") + ")")
    db.commit()
for name in ["memories_1.sqlite", *(["memories_v2_1.sqlite"] if newer else [])]:
    db = sqlite3.connect(home / name)
    db.execute("create table " + ("tasks" if FAULT == "no jobs table" else "jobs") + " (kind text)")
    if (feature or FAULT == "queues") and FAULT != "no jobs table" and name == "memories_1.sqlite":
        db.execute("insert into jobs values ('consolidate')")
    db.commit()
print(json.dumps({"type": "thread.started"}))
if FAULT == "fails" and not feature:
    sys.exit("no turn")
if FAULT == "errors" and not feature:
    print(json.dumps({"type": "item.completed", "item": {"type": "error", "message": "A tool did not start."}}))
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}}))
print(json.dumps({"type": "turn.completed"}))
'''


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

    def codex(self, fault="NONE"):
        path = self.root / f"codex {fault}"
        path.write_text(CODEX.replace("PYTHON", sys.executable).replace('FAULT = "NONE"', f"FAULT = {fault!r}"),
                        encoding="utf-8")
        path.chmod(0o700)
        return path

    def compare(self, fault="NONE", store="v1", key="shogun"):
        """One comparison, as `main` makes it: what failed and what it notes."""
        self.count += 1
        name, argv, cwd, events = check.lists(self.family)[key]
        runs = [check.turn(self.codex(fault), each, cwd, store, self.root / f"{self.count}-{label}")
                for label, each in (("control", check.without(argv, name)), ("switches", argv))]
        return check.compare(*runs, events)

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
        for line in ("the control: 2 requests (1 of the turn, 1 other: '## Memory Writing Agent: Phase 2 (Consolidation)', "
                     "0 GET); memory in 1; threads enabled; memory jobs 1",
                     "the turn with the switches: 1 requests (1 of the turn, 0 other, 0 GET); memory in 0; "
                     "threads disabled; memory jobs 0",
                     "the global instruction: present in both", "the MCP server: a tool in both",
                     "web search: offered in both",
                     "the judge's check of the events: accept in the control, accept with the switches"):
            self.assertIn(f"  {line}\n", out)
        # What differs from run to run is replaced before the comparison, and the count of each kind is printed.
        self.assertIn("  left out of the comparison: the run's folder (2 places), the provider's port (2 places), "
                      "ids (2 places), times (4 places)\n", out)
        # The text that only the control sends is named by where it begins and kept whole for reading.
        self.assertIn("  the two requests are the same but for the memory text (77 characters in 1 places, beginning "
                      "'## Memory'; all of it is in removed.txt with --keep)\n", out)
        self.assertEqual((self.root / "kept/0-v1-shogun-control/removed.txt").read_text(),
                         f"\n## Memory\n# Memory\n\n{check.MEMORY}: the user keeps a zebra named Kilo.\n")
        # Each turn had a home of its own under the folder to keep, with the planted memory of its store alone.
        self.assertEqual(len(list((self.root / "kept").glob("*/home/state_5.sqlite"))), 12)
        self.assertTrue((self.root / "kept/0-v2-judge-control/home/memories_v2/memory_summary.md").is_file())
        self.assertFalse((self.root / "kept/0-v2-judge-control/home/memories").exists())
        self.assertEqual((self.root / "kept/0-v1-niten-switches/request-0.txt").read_text().splitlines()[0],
                         "POST /v1/responses")

    def test_a_release_without_the_newer_store_is_said_to_have_none(self):
        code, out = self.main(self.codex("one store"), "--family", self.family)
        self.assertEqual((code, out.count(": ok\n")), (0, 3), out)
        self.assertIn("codex-cli 9.9.9, store v2: this release has no such store\n", out)

    def test_every_fault_fails_the_comparison(self):
        for fault, reason in {
            "reads": "the planted memory reached a request with the switches",
            "gzip reads": "the planted memory reached a request with the switches",
            "queues": "memory jobs with the switches: {'memories_1.sqlite': 1}",
            "consolidates": "1 requests with the switches are not the turn: '## Memory Writing Agent: Phase 2",
            "marks": "the thread with the switches is marked ['enabled'], not disabled",
            "drops the tool": "the MCP server: tool in the control, None with the switches",
            "drops the rule": "the global instruction: True in the control, False with the switches",
            "differs": 'the requests differ at request.store: the control has "", the other has true',
            "fails": "the turn with the switches did not complete (exit 1",
            "blind": "the control got no planted memory, so the check cannot tell what the switches keep out",
            "no state": "the Codex home has no state database (state_*.sqlite)",
            "no column": "state_5.sqlite has no `memory_mode` for its threads",
            "no jobs table": "memories_1.sqlite has no table `jobs` (it has tasks)",
        }.items():
            with self.subTest(fault):
                try:
                    failed, _ = self.compare(fault)
                except check.Unknown as cause:  # `main` reports it as the failure of the comparison
                    failed = [str(cause)]
                self.assertTrue(any(line.startswith(reason) for line in failed), failed)
        # One binary that fails does not hide the next, and the exit code says that something failed.
        code, out = self.main(self.codex("reads"), self.codex(), "--family", self.family)
        self.assertEqual((code, out.count(": FAILED\n"), out.count(": ok\n")), (1, 6, 6), out)

    def test_forms_that_differ_between_releases_pass(self):
        for fault, note in (("deferred", "the MCP server: a deferred namespace in both"),
                            ("repeats", "the control: 3 requests (2 of the turn, 1 other"),
                            ("gzip", "the two requests are the same but for the memory text")):
            with self.subTest(fault):
                failed, notes = self.compare(fault, store="v2")
                self.assertEqual(failed, [])
                self.assertTrue(any(line.startswith(note) for line in notes), notes)

    def test_the_judge_must_not_lose_its_events(self):
        failed, notes = self.compare("errors", key="judge")
        self.assertEqual(failed, ["the judge's check of the events accepts the control and not the turn with the switches"])
        self.assertIn("the judge's check of the events: accept in the control, discard with the switches", notes)
        self.assertIn("an error among the events: A tool did not start.", notes)

    def test_the_lists_come_from_the_sources_or_nothing_runs(self):
        found = check.lists(self.family)
        self.assertEqual((found["shogun"][1], found["niten"][1], found["judge"][1]), (REVIEWER, REVIEWER, BLIND))
        self.assertIn("'accept' if 'turn.completed' in k", found["judge"][3])
        self.assertEqual(check.without(REVIEWER, "a list"),
                         [item for number, item in enumerate(REVIEWER) if number not in (4, 5, 17, 18)])
        for family, reason in (
                (self.sources(niten=NITEN.replace('"-c", "memories.generate_memories=false",\n', "")),
                 "Niten's reviewer passes `-c memories.generate_memories=false` 0 times, not once"),
                (self.sources(shogun=SHOGUN.replace('"--disable", "memories", ', "")),
                 "Shogun's reviewer passes `--disable memories` 0 times, not once"),
                (self.sources(shogun=SHOGUN.replace('"-c", "agents.enabled=false"', '"-c", extra(settings)')),
                 "this check does not know the argument after `-c`"),
                (self.sources(shogun=SHOGUN + SHOGUN), "builds 2 lists of Codex arguments, not one"),
                (self.sources(judge="No command here.\n"),
                 "holds 0 judge commands and 0 checks of its events, not one of each")):
            with self.subTest(reason):
                code, out = self.main(self.codex(), "--family", family)
                self.assertIn(reason, str(code))
                self.assertEqual(out, "")  # nothing ran

    def test_a_body_that_cannot_be_read_is_not_skipped(self):
        with self.assertRaisesRegex(check.Unknown, "the encoding br, which this check cannot read"):
            check.text({"encoding": "br", "body": b"x"})
        self.assertEqual(check.text({"encoding": "GZIP", "body": check.gzip.compress(b"a body")}), "a body")
        self.assertEqual(check.differences({"a": [1, {"b": "first MEMORY last"}]}, {"a": [1, {"b": "first last"}], "c": 2}),
                         [("request.a[1].b", "MEMORY ", ""), ("request.c", "", 2)])

    @unittest.skipUnless(FAMILY, "Set TEST_FAMILY to trusted sibling checkouts")
    def test_the_real_sources(self):
        real, copies = check.lists(Path(FAMILY).resolve()), check.lists(self.family)
        self.assertEqual({key: value[1] for key, value in real.items()}, {key: value[1] for key, value in copies.items()})
        self.assertEqual(real["judge"][3], copies["judge"][3])


if __name__ == "__main__":
    unittest.main()
