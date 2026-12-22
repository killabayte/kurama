from datetime import date
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hakke.cli import main
from hakke.clients import SCREENED, Refused
from hakke.engine import Engine, binding, nonce, report, spent
from hakke.store import ROOT, Stop, create, load, locked, now, packets, read, stages, validate


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        env = patch.dict(os.environ, KURAMA_HOME=str(self.base/"state"),
                         CLAUDE_CONFIG_DIR=str(self.base/"claude"))
        env.start()
        self.addCleanup(env.stop)
        self.repo = str(self.base/"project")
        self.cfg = read(ROOT/"models.json")
        self.folder = create([self.repo], ROOT.parent, self.cfg, ["Example"], 8, 2, False)

    def engine(self):
        path, state = load(self.repo, self.folder.name)
        return Engine(path, state)

    def test_stages(self):
        self.assertEqual(stages("# Plan\n## Stage 1: Build\n~~~md\n## Stage 1: Sample\n~~~\n"
                                "## Stage 2: Verify"), ["Build", "Verify"])
        for malformed in ("", "## Stage 2: Wrong", "## Stage 1: A\n## Stage 2: A",
                          "## Stage 1: A\n~~~", "## stage 1: missing"):
            with self.assertRaises(Stop):
                stages(malformed)

    def test_pinned_models(self):
        for level in ("low", "xhigh"):  # xhigh was the default before Opus 5.6
            self.cfg["shinobi"]["effort"]=level
            with self.assertRaisesRegex(Stop, "Shinobi at high"):
                validate(self.cfg)
        self.assertEqual(self.engine().s["models"]["shinobi"]["effort"], "high")

    def test_concurrent(self):
        with locked(["a", "b"]):
            with self.assertRaises(Stop):
                with locked(["c", "b"]):
                    self.fail()
            with locked(["d"]):
                pass

    def test_no_silent_replay(self):
        changed=[]
        def call():
            changed.append("effect")
            return {"ok": True}
        self.engine().model("shinobi", call)
        # Reload from disk with pending call plus durable result.
        self.assertTrue(self.engine().model("shinobi", call)["ok"])
        self.assertEqual(changed, ["effect"])
        self.assertEqual(spent(self.engine().s), 1)

    def test_failed_call_reserved(self):
        with self.assertRaises(Stop):
            self.engine().model("shinobi", lambda: (_ for _ in ()).throw(Stop("offline")))
        with self.assertRaises(Stop):
            self.engine().model("shinobi", lambda:self.fail())
        self.engine().retry()
        self.assertEqual(self.engine().s["calls"][0]["status"], "interrupted")

    def test_limits(self):
        with self.assertRaises(Stop):
            self.engine().model("over", lambda:self.fail(), 9)
        self.assertEqual(spent(self.engine().s), 0)
        with self.assertRaises(Stop):
            create([str(self.base)], ROOT.parent, self.cfg, ["example"], 9, 2, False)

    def test_memory_packets_bind_approval(self):
        fact = dict(key="stage.probe", version=1, value="Use /ready", source="ADR-7", expires=str(date.today()))
        def packet(digest=None, **changes):
            body = dict(schema="omokage.context.v1", scope="p1", reader="shogun", facts=[fact])
            body.update(changes)
            raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
            return {"payload": body, "sha256": digest or hashlib.sha256(raw).hexdigest()}
        def load(*rows):
            files = [self.base/f"packet{i}.json" for i in range(len(rows))]
            for file, row in zip(files, rows):
                file.write_text(json.dumps(row))
            return packets(files)
        good = packet()
        for bad in ([packet("0"*64)], [packet(reader="kagami")], [packet(schema="other")], [good, good],
                    [packet(facts=[fact, fact])], [good["payload"]], [packet(facts=[])], [packet(note="x")],
                    [packet(facts=[dict(fact, version=True)])], [packet(facts=[dict(fact, value="")])],
                    [packet(scope=["p1"])], [good, packet(reader="niten", scope="p2")],
                    [packet(facts=[dict(fact, expires="2026-01-01")])]):
            with self.subTest(bad=bad), self.assertRaises(Stop):
                load(*bad)
        # The fact expires today. The date is inclusive.
        self.assertEqual([row["reader"] for row in load(good, packet(reader="niten"))], ["niten", "shogun"])
        engine = self.engine()
        engine.s.update(plan=str(self.base), stages=["Build"], approval="key", phase="draft")
        with patch("hakke.engine.read", return_value={"review": {"id": "r1", "digest": "d1"}}), \
                patch.object(Path, "read_bytes", return_value=b"reviewed"):
            keys = {binding(engine.s)}
            for row in (good, packet(facts=[dict(fact, version=2)]), good):
                engine.s["memory"] = [{k:v for k, v in load(row)[0].items() if k != "payload"}]
                keys.add(binding(engine.s))
        self.assertEqual(len(keys), 3)
        with self.assertRaisesRegex(Stop, "outside"):
            create([self.repo], ROOT.parent, self.cfg, ["Example"], 8, 2, False, [dict(path=self.repo+"/packet")])
        # A review loads no packet. A receipt stays as the model wrote it. Only the pause reason is cleaned.
        row = {"status": "needs_input", "requests": ["Why Use /ready?"]}
        with patch.object(engine.c, "call", return_value=row):
            self.assertEqual([engine.c.shogun("review", "plan"), engine.c.values], [row, []])
            engine.plan()
        self.assertEqual([read(file) for file in self.folder.glob("call-*.json")], [row])
        self.assertEqual(report(engine.s, self.folder)["reason"], ["Why [memory]?"])
        engine.wait("Conflict", "work")
        # A refused resume keeps the retry and the budget, with or without --retry.
        with patch("hakke.cli.repo", return_value=self.repo):
            for flags in (["--retry"], []):
                self.assertEqual(main(["resume", self.folder.name, *flags, "--extend", "2"]), 2)
            # A new run has read every packet. Its first pause hides a fact that no call has delivered yet.
            with patch("hakke.cli.screen"), patch("sys.stdin.read", return_value="Task"), patch("builtins.print"), \
                    patch.object(Engine, "model", return_value={"data": {"blocked": "Why Use /ready?"}}):
                main(["research", "--local", "--memory", str(self.base/"packet0.json")])
        self.assertIn("Why [memory]?", [read(file)["reason"] for file in self.folder.parent.glob("*/state.json")])
        engine = self.engine()
        self.assertEqual([engine.s[k] for k in ("phase", "retry", "max_calls")], ["needs_input", "work", 8])
        receipt = self.folder/"current-shogun.json"
        passed = dict(current=True, sha256=good["sha256"], nonce=nonce(engine.s), checked=now())
        for stale in (dict(passed, nonce="other"), dict(passed, sha256="0"*64), {"current": True},
                      dict(passed, checked="2026-01-01T00:00:00+00:00"),
                      dict(passed, checked="2999-01-01T00:00:00+00:00")):
            receipt.write_text(json.dumps(stale))
            with self.subTest(stale=stale), self.assertRaisesRegex(Stop, "fresh check"):
                engine.fresh()
        receipt.write_text(json.dumps(passed))
        engine.fresh()
        with self.assertRaisesRegex(Stop, "fresh check"):
            engine.fresh()

    def test_existing_options(self):
        fact = dict(key="stage.probe", version=1, value="Use /ready", source="ADR-7", expires=str(date.today()))
        body = dict(schema="omokage.context.v1", scope="p1", reader="shinobi", facts=[fact])
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        (self.base/"packet.json").write_text(json.dumps({"payload": body, "sha256": hashlib.sha256(raw).hexdigest()}))
        brief = self.base/"brief"
        brief.mkdir()
        found = [dict(kind="fact", claim="Read", impact="None", refs=["T1"]),
                 dict(kind="alternative", claim="`tool --by worker` prints it. Use /ready too.", impact="Check: run it.",
                      coverage="full", refs=["T1", "L2"]),
                 dict(kind="alternative", claim="A cron entry", impact="Misses retries.", coverage="partial",
                      refs=["T1", "W1"]), dict(kind="alternative", claim="No coverage", impact="Old", refs=["L2"])]
        (brief/"evidence.json").write_text(json.dumps(dict(findings=found, sources={
            "T1": {"kind": "user"}, "W1": {"kind": "web"},
            "L2": dict(kind="local", repo=1, path="tool.py", start=3, end=9)})))
        engine = self.engine()
        s = engine.s
        s.update(report=str(brief/"report.md"), research="shinobi-run", reuse=2, phase="researched")
        def shown(stale, **kw):
            reply = {"return_value": {"stale": stale, "revision": {"dir": "brief"}}} if stale is not None else kw
            with patch.object(engine.c, "call", **reply) as call:
                out = report(s, self.folder, engine.c)
            if call.called:  # a status report must not hang on the helper
                self.assertEqual(call.call_args.kwargs["timeout"], 60)
            return out
        out = shown([])
        self.assertTrue(out["can_stop"])
        self.assertEqual([[r[k] for k in ("finding", "coverage", "no_change", "current", "sources")]
                          for r in out["existing"]], [[2, "full", True, True, ["1:tool.py:3-9"]],
                                                      [3, "partial", False, True, []]])
        self.assertIn(f"stop {s['id']}: nothing was changed and nothing is accepted", out["next"])
        # A changed file withdraws only the option that cites it. A changed brief or no answer withdraws all.
        self.assertEqual([r["current"] for r in shown(["L2"])["existing"]], [False, True])
        # So does a brief that Shinobi retired or replaced, a reply that is no list and a helper that hangs.
        for stale, kw in ((["report"], {}), (None, {"side_effect": Stop("no helper")}), (None, {"return_value": {}}),
                          (None, {"return_value": {"stale": [], "revision": None}}),
                          (None, {"return_value": {"stale": [], "revision": {"dir": "report-later"}}}),
                          (None, {"return_value": {"stale": "L2", "revision": {"dir": "brief"}}}),
                          (None, {"side_effect": subprocess.TimeoutExpired("shinobi", 60)})):
            out = shown(stale, **kw)
            self.assertEqual([[r["current"] for r in out["existing"]], "Do not rely on it" in out["next"]],
                             [[None, None], True])
        # Without the researcher's number there is no recommendation, and a number for another finding is none.
        s["reuse"] = None
        self.assertEqual([shown([])["next"], shown([])["existing"][0]["no_change"]], [f"resume {s['id']}", False])
        # Fact values of the run's packets stay out of a report. A packet that cannot be read hides the text.
        s.update(reuse=2, memory=[dict(reader="shinobi", scope="p1", versions={"stage.probe": 1},
                                       path=str(self.base/"packet.json"), sha256=hashlib.sha256(raw).hexdigest())])
        self.assertEqual(shown([])["existing"][0]["claim"], "`tool --by worker` prints it. [memory] too.")
        (self.base/"packet.json").write_text("{}")
        out = shown([])
        self.assertEqual([sorted(set(found[1])-set(out["existing"][0])), out["existing"][0]["current"]],
                         [["claim", "impact", "kind"], True])
        # No brief, a brief that is no JSON and a stopped run: the report still answers.
        (brief/"evidence.json").write_text("{")
        self.assertEqual(shown([])["existing"], [])
        s.update(report=None, phase="stopped")
        self.assertIn("Nothing is accepted", report(s, self.folder)["next"])
        # Stop needs a brief or a plan, and no implementation call. The offer in `next` follows the same rule.
        (brief/"evidence.json").write_text(json.dumps(dict(findings=found, sources={
            "T1": {"kind": "user"}, "W1": {"kind": "web"},
            "L2": dict(kind="local", repo=1, path="tool.py", start=3, end=9)})))
        s.update(memory=None, report=str(brief/"report.md"))
        for phase, calls, ok in (("researched", [], True), ("awaiting_approval", [dict(role="shogun.draft")], True),
                                 ("awaiting_approval", [dict(role="niten.work")], False),
                                 ("researched", [dict(role="niten.review.1")], False), ("needs_input", [], False),
                                 ("ready", [], False), ("done", [], False), ("stopped", [], False)):
            s.update(phase=phase, calls=[dict(call, units=1) for call in calls], approval="key")
            with self.subTest(phase=phase, calls=calls):
                out = shown([])
                self.assertEqual([out["can_stop"], f"stop {s['id']}" in out["next"]], [ok, ok])
                if calls and not ok:
                    self.assertIn("has already built", out["next"])
                if ok:
                    engine.stop()
                    self.assertEqual([s["phase"], s["approval"], s["events"][-1][2]], ["stopped", None, "user stopped"])
                else:
                    with self.assertRaisesRegex(Stop, "before any implementation"):
                        engine.stop()

    def test_refused_citation(self):
        said = "python3 exited 2. shinobi: a.py holds a possible credential. Cite it as internal evidence (I1) by "
        tail = "path and line, without the value."
        self.assertTrue(SCREENED.search(said+tail))
        self.assertTrue(SCREENED.search("python3 exited 2. shinobi: .env matches a private path rule. Cite it as "
                                        "internal evidence (I1) by "+tail[:-1]+", or ask the user."))
        # Not a path that holds the words, another refusal of `read`, or the sentence of another helper.
        for other in (said+tail+" is not a tracked file of this repository", said+tail.replace("value", "values"),
                      "python3 exited 2. shinobi: a.bin is binary or larger than 2 MiB",
                      "python3 exited 2. shinobi: Run not found", said.replace("shinobi", "shogun")+tail):
            self.assertIsNone(SCREENED.search(other), other)

        class Client:
            """A researcher and a helper whose `read` answers in turn: an error to raise, or a sealed brief."""
            def __init__(self, *replies):
                self.replies, self.asked = list(replies), 0

            def exa(self):
                pass

            def hide(self, data):
                return data

            def research(self):
                self.asked += 1
                if self.replies[0] == "dies":
                    raise Stop(self.replies.pop(0))
                return {"data": {"blocked": "", "findings": []}}

            def seal(self, data):
                reply = self.replies.pop(0)
                if isinstance(reply, Exception):
                    raise reply
                return "shinobi-run", {"report": "report.md", "status": "ready"}

        def run(client, folder=None):
            path, state = load(self.repo, (folder or self.folder).name)
            engine = Engine(path, state, client)
            try:
                engine.drive(until_research=True)
            except Stop as exc:
                return engine, str(exc)
            return engine, None

        refusal, notes = Refused(said+tail), lambda s: [event[2] for event in s["events"]]
        # The process died between the receipt of the first call and its step. The receipt is used once, the
        # refusal is recorded before the next call, and only that call is made.
        self.engine().model("shinobi", lambda: {"data": {"blocked": "", "findings": []}})
        client = Client(refusal, "sealed")
        s = run(client)[0].s
        self.assertEqual([client.asked, s["phase"], len(s["calls"]), s["repairs"], s["corrected"], s["last_rejection"]],
                         [1, "researched", 2, 1, False, None])
        self.assertEqual(notes(s)[-4:], ["reserved shinobi", "citation refused", "reserved shinobi",
                                         "evidence sealed"])
        # The automatic call dies. The saved state already holds the spent allowance, so neither the operator's
        # retry nor a reload buys another: the next refusal waits.
        folder = create([self.repo], ROOT.parent, self.cfg, ["Example"], 8, 2, False)
        client = Client(refusal, "dies", refusal)
        engine, error = run(client, folder)
        self.assertEqual([error, engine.s["phase"], engine.s["pending"], engine.s["corrected"]],
                         ["dies", "research", 1, True])
        engine = Engine(*load(self.repo, folder.name), client)
        engine.retry()
        engine.drive(until_research=True)
        s = load(self.repo, folder.name)[1]
        self.assertEqual([client.asked, s["phase"], s["retry"], len(s["calls"]), s["repairs"]],
                         [3, "needs_input", "research", 3, 1])
        self.assertEqual([call["status"] for call in s["calls"]], ["recorded", "interrupted", "recorded"])
        # A state that an earlier release saved has no `corrected`: it reads as not yet used.
        folder = create([self.repo], ROOT.parent, self.cfg, ["Example"], 8, 2, False)
        self.assertNotIn("corrected", load(self.repo, folder.name)[1])
        client = Client(refusal, refusal)
        s = run(client, folder)[0].s
        self.assertEqual([client.asked, s["phase"], s["reason"]], [2, "needs_input", "Evidence rejected. "+said+tail])

    def test_graph_tool(self):
        from hakke.graph import Graph, reply
        graph = Graph(str(self.base/"no-helper.py"), self.base/"graph.jsonl", "4", [self.repo])
        ask = lambda **given: json.loads(reply(graph, dict(id=1, method="tools/call", params=dict(
            name="graph", arguments=given)))["result"]["content"][0]["text"])
        self.assertIsNone(reply(graph, dict(method="notifications/initialized")))
        self.assertEqual(reply(graph, dict(id=1, method="initialize", params={}))["result"]["capabilities"],
                         {"tools": {}})
        self.assertEqual([reply(graph, dict(id=2, method="tools/list"))["result"]["tools"][0]["name"],
                          reply(graph, dict(id=3, method="resources/list"))["error"]["code"],
                          reply(graph, dict(id=4, method="tools/call", params={"name": "shell"}))["error"]["code"]],
                         ["graph", -32601, -32601])
        # A question that the tool refuses, an option in place of a name and a helper that is gone: every answer
        # says to search as usual, and the record holds no name.
        for given in (dict(question="consumers", node="--help"), dict(question="shell", node="settle"),
                      dict(question="path", node="a", other="-b"), dict(node="settle"), dict(question="consumers"),
                      dict(question="consumers", node="settle", depth="6"),
                      dict(question="consumers", node="settle", run="x"), dict(question="consumers", node="settle")):
            with self.subTest(given=given):
                self.assertEqual([ask(**given)["status"], "Search with your own tools" in ask(**given)["note"]],
                                 ["unavailable", True])
        rows = [json.loads(line) for line in (self.base/"graph.jsonl").read_text().splitlines()]
        self.assertEqual([len(rows), {row["call"] for row in rows}, {row["status"] for row in rows}],
                         [16, {4}, {"unavailable"}])
        self.assertNotIn("settle", (self.base/"graph.jsonl").read_text())
        graph.close()  # no probe run was made: nothing to remove

    def test_previous_state_and_settings(self):
        from hakke.store import home
        from hakke.cli import parser
        fresh = self.base/"kurama"
        with patch.dict(os.environ, {"XDG_STATE_HOME":str(self.base)}, clear=True):
            self.assertEqual(home(), fresh)
            os.environ.update(KURAMA_HOME=str(fresh), KURAMA_FAMILY=str(fresh))
            self.assertEqual(home(), fresh)
            self.assertEqual(parser().parse_args(["doctor"]).family, fresh)

    def test_installer(self):
        env = dict(os.environ, HOME=str(self.base))
        cmd = [sys.executable, ROOT/"install.py"]
        tool = self.base/".local/bin/kurama"
        skills = self.base/"claude/skills"
        for flags, link in ((["--cli"], tool), ([], skills/"kurama")):
            for _ in range(2):
                subprocess.run(cmd+flags, env=env, check=True, capture_output=True)
            self.assertTrue(link.is_symlink())
            launch = [tool] if link == tool else [sys.executable, link/"run.py"]
            self.assertIn("Kurama", subprocess.check_output(launch+["--version"], cwd=self.base, text=True, env=env))
            subprocess.run(cmd+flags+["--uninstall"], env=env, check=True, capture_output=True)
            self.assertFalse(link.is_symlink())
            link.write_text("unrelated")
            self.assertNotEqual(subprocess.run(cmd+flags, env=env, capture_output=True).returncode, 0)
            self.assertEqual(link.read_text(), "unrelated")
