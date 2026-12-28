from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hakke.cli import main
from hakke.clients import SCREENED, WORK, Refused, invoke, stops
from hakke.engine import Engine, binding, nonce, report, spent
from hakke.retro import commands, retro, split
from hakke.store import ROOT, Stop, create, load, locked, logged, now, packets, read, stages, validate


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

    def test_the_reason_of_a_failed_claude_call(self):
        """Claude Code gives it in `result` on stdout. Only its words are cleaned, and before they are cut."""
        client = self.engine().c
        client.root = self.base
        client.values = ["1", "secret"]
        client.env["PATH"] = str(self.base)+os.pathsep+client.env["PATH"]
        tool = self.base/"claude"
        def told(out, err="tag 1", code=1):
            tool.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nsys.stdout.write({out!r})\n"
                            f"sys.stderr.write({err!r})\nsys.exit({code})\n")
            tool.chmod(0o700)
            with self.assertRaises(Stop) as caught:
                client.claude("niten", "Work", {}, WORK)
            return str(caught.exception)
        answer = lambda text, **more: json.dumps(dict(type="result", subtype="success", is_error=True, result=text, **more))
        self.assertEqual(told(answer("You have hit your limit. Resets 3pm.\n")),
                         "claude exited 1. You have hit your limit. Resets 3pm.")
        self.assertEqual(told(answer("Error 1 at secret")), "claude exited 1. Error [memory] at [memory]")
        self.assertEqual(told(answer("a"*645+"secret, and more")), "claude exited 1. "+"a"*645+"[memo")
        # No usable reason: the end of stderr, as before.
        for out in ("", "no json", "[]", "null", '{"result": "of another tool"}', answer(" \n"), answer(None), answer(3)):
            with self.subTest(out=out):
                self.assertEqual(told(out), "claude exited 1. tag [memory]")
        self.assertEqual(told("", "secret"+"b"*648), "claude exited 1. y]"+"b"*648)
        # An unsuccessful answer with exit 0.
        self.assertEqual(told(answer("Hit secret limit"), code=0), "Claude niten did not complete, exit code 0. Hit [memory] limit")
        for out in (answer(""), '{"type": "result", "subtype": "error_max_turns", "is_error": false}'):
            self.assertEqual(told(out, code=0), "Claude niten did not complete. Check permissions and model access.")
        # A helper that fails keeps its own stderr, also with such an answer on stdout, and nothing in it is replaced.
        with self.assertRaisesRegex(Stop, r"exited 1\. secret 1$"):
            invoke([sys.executable, "-c", f"import sys; print({answer('Of Claude')!r}); sys.exit('secret 1')"],
                   self.base, client.env)

    def test_a_signal_while_a_client_starts(self):
        """It waits until the client has a handle. Before that nobody could stop the client."""
        for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            self.addCleanup(signal.signal, name, signal.getsignal(name))
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        stops.trap()
        self.addCleanup(setattr, stops, "asked", False)
        real, started = subprocess.Popen, []
        def popen(*args, **more):
            started.append(real(*args, **more))
            os.kill(os.getpid(), signal.SIGTERM)
            return started[0]
        with patch("hakke.clients.subprocess.Popen", popen), self.assertRaises(KeyboardInterrupt):
            invoke([sys.executable, "-c", "import time; time.sleep(20)"], self.base, dict(os.environ))
        self.assertEqual(started[0].poll(), -signal.SIGTERM)
        for pipe in (started[0].stdin, started[0].stdout, started[0].stderr):
            pipe.close()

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

    def test_judged_result(self):
        """Niten's `complete` with the version and digest of Kagami's last verdict is the result that Kagami judged.
        It is not taken for a final review that left no receipt, and after an implementation defect it is not
        checked again, also in a state that an earlier release saved at `verify`."""
        class Client:
            deps = {"niten": "niten.py"}

            def hide(self, data):
                return data

            def call(self, name, *args, **options):
                raise Stop("asked "+name)

        live = {"status": "complete", "stage": "final", "version": "v2", "result_sha256": "new"}
        same = {"version": "v2", "result_sha256": "new"}
        def engine(**state):
            folder = create([self.repo], ROOT.parent, self.cfg, ["Example"], 8, 2, False)
            engine = Engine(*load(self.repo, folder.name), Client())
            engine.s.update(stage="final", plan="plan", **state)
            engine.check, engine.niten_status = lambda: None, lambda: dict(live)
            return folder, engine

        for seen, recovered in ((None, True), ({"version": "v2", "result_sha256": "old"}, True),
                                ({"version": "v1", "result_sha256": "new"}, True), (same, False)):
            folder, run = engine(phase="code_review", findings=seen)
            with self.assertRaises(Stop):
                run.model("niten.review.final", lambda: (_ for _ in ()).throw(Stop("killed")))
            run.retry()
            self.assertEqual([(folder/"call-0.json").exists(), run.s["pending"], run.s["calls"][0]["status"]],
                             [True, 0, "reserved"] if recovered else [False, None, "interrupted"], seen)
        # Kagami is asked for another result, and for the same one when the user asks for a new check or the
        # last check was blocked.
        for verdict, seen in (("IMPLEMENTATION_DEFECT", {"version": "v2", "result_sha256": "old"}), (None, same),
                              ("BLOCKED", same)):
            _, run = engine(phase="verify", verdict=verdict, findings=seen)
            with self.assertRaises(Stop) as asked:
                run.verify()
            self.assertEqual([str(asked.exception), run.s["calls"][0]["role"]], ["asked kagami", "kagami"])
        _, run = engine(phase="verify", verdict="IMPLEMENTATION_DEFECT", findings=same)
        run.verify()
        self.assertEqual([run.s["phase"], run.s["retry"], run.s["calls"]], ["needs_input", "work", []])
        self.assertIn("no changed implementation", run.s["reason"])

    def test_limits(self):
        with self.assertRaises(Stop):
            self.engine().model("over", lambda:self.fail(), 9)
        self.assertEqual(spent(self.engine().s), 0)
        with self.assertRaises(Stop):
            create([str(self.base)], ROOT.parent, self.cfg, ["example"], 9, 2, False)

    def test_a_stuck_plan_pauses_with_its_findings_and_only_their_words_are_cleaned(self):
        facts = [dict(key=f"stage.{name}", version=1, value=value, source="ADR-7", expires=str(date.today()))
                 for name, value in (("level", "major"), ("step", "1"))]
        body = dict(schema="omokage.context.v1", scope="p1", reader="shogun", facts=facts)
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        (self.base/"packet.json").write_text(json.dumps({"payload": body, "sha256": hashlib.sha256(raw).hexdigest()}))
        finding = {"id": "CHECK-01", "level": "major", "detail": "Step 1 has a major gap"}
        cleaned = [{"id": "CHECK-01", "level": "major", "detail": "Step [memory] has a [memory] gap"}]

        def paused(row):
            engine = self.engine()
            engine.s.update(plan=str(self.base), phase="draft", pending=None, calls=[],
                            memory=[{k: v for k, v in packets([self.base/"packet.json"])[0].items() if k != "payload"}])
            for file in self.folder.glob("call-*.json"):
                file.unlink()
            with patch.object(engine.c, "call", return_value=row):
                engine.plan()
            self.assertEqual(engine.c.values, ["major", "1"])
            # The receipt of the call stays as Shogun gave it, and so does the row that the engine was handed.
            self.assertEqual([read(file) for file in self.folder.glob("call-*.json")], [row])
            saved = read(self.folder/"state.json")
            self.assertEqual([saved["phase"], saved["retry"]], ["needs_input", None])
            self.assertEqual(report(engine.s, self.folder)["reason"], saved["reason"])
            return engine, saved["reason"]

        # Shogun gives `revise` with a stuck finding and no request: the reason is its findings.
        stuck = {"status": "revise", "stuck": ["CHECK-01"], "requests": [], "findings": [dict(finding)]}
        engine, reason = paused(stuck)
        self.assertEqual(reason, cleaned)
        self.assertEqual(stuck["findings"], [finding])
        # Only the three documented fields of a finding go into the reason.
        self.assertEqual(paused({**stuck, "findings": [{**finding, "note": "kept in the receipt"}]})[1], cleaned)
        # Anywhere else a value is replaced wherever it stands, also under these two keys.
        self.assertEqual(engine.c.hide({"id": "CHECK-01", "level": "major"}), {"id": "CHECK-0[memory]", "level": "[memory]"})
        # A request comes before the findings and is a text, cleaned as before. So is a list of another form.
        self.assertEqual(paused({**stuck, "requests": ["Is step 1 a major one?"]})[1], ["Is step [memory] a [memory] one?"])
        self.assertEqual(paused({**stuck, "findings": [{"id": "CHECK-01", "level": "major"}]})[1],
                         [{"id": "CHECK-0[memory]", "level": "[memory]"}])
        self.assertEqual(paused({**stuck, "findings": [{**finding, "id": {"name": "CHECK-01"}}]})[1],
                         [{"id": {"name": "CHECK-0[memory]"}, "level": "[memory]", "detail": cleaned[0]["detail"]}])
        self.assertEqual(paused({"status": "needs_input", "requests": [], "findings": []})[1], "Clarify the plan")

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
        # Short values that also stand in a reference, a source and a coverage of the brief below.
        short = [{**fact, "key": key, "value": value} for key, value in (("a.digit", "1"), ("b.word", "full"),
                                                                           ("c.path", "tool.py"))]
        body = dict(schema="omokage.context.v1", scope="p1", reader="shinobi", facts=[*short, fact])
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
        row = shown([])["existing"][0]
        self.assertEqual(row["claim"], "`tool --by worker` prints it. [memory] too.")
        # The fields that no model wrote stay whole, so the references and the path still resolve.
        self.assertEqual([row[k] for k in ("finding", "coverage", "refs", "sources", "current")],
                         [2, "full", ["T1", "L2"], ["1:tool.py:3-9"], True])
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
            state["research_only"] = True  # the client below has no planner
            engine = Engine(path, state, client)
            try:
                engine.drive()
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
        engine.drive()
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

    def test_command_log(self):
        state=self.engine().s
        before=(self.folder/"state.json").read_bytes()
        mark=nonce(state)
        for name, error in (("resume", None), ("resume", Stop("budget")), ("implement", KeyboardInterrupt())):
            try:
                with logged(self.folder, state, name, now()):
                    state["phase"]="plan"
                    if error:
                        raise error
            except (Stop, KeyboardInterrupt) as raised:
                self.assertIs(raised, error)
        lines=[json.loads(line) for line in (self.folder/"commands.jsonl").read_text().splitlines()]
        self.assertEqual([[line["command"], line["event"], line["phase"]] for line in lines],
                         [["resume", "start", "research"], ["resume", "end", "plan"], ["resume", "start", "plan"],
                          ["resume", "end", "plan"], ["implement", "start", "plan"], ["implement", "end", "plan"]])
        self.assertEqual([len({line["id"] for line in lines}), {len(line) for line in lines}], [3, {5}])
        with logged(self.folder, state, "run", "2026-01-01T00:00:00+00:00"):  # a start before the run had a folder
            pass
        last=(self.folder/"commands.jsonl").read_text().splitlines()[-2:]
        self.assertEqual([json.loads(line)["time"] == "2026-01-01T00:00:00+00:00" for line in last], [True, False])
        # It is no saved step.
        self.assertEqual([(self.folder/"state.json").read_bytes(), nonce(state)], [before, mark])
        # A line that cannot be written stops nothing, and an unreadable log is no log. So is an empty one.
        (self.folder/"commands.jsonl").write_text("")
        self.assertIsNone(commands(self.folder))
        (self.folder/"commands.jsonl").unlink()
        (self.folder/"commands.jsonl").mkdir()
        with logged(self.folder, state, "resume", now()):
            state["phase"]="written"
        self.assertEqual([state["phase"], commands(self.folder)], ["written", None])

    def test_time_split(self):
        """The parts by hand: saved steps, calls and commands on a line of seconds."""
        at=lambda second: datetime.fromtimestamp(1_700_000_000+second, timezone.utc).isoformat(timespec="seconds")
        def told(steps, calls, *lines):
            """`calls` are (reservation, receipt). `lines` are (command, second, phase at the end), None for a start."""
            events=sorted([[at(time), "x", "step"] for time in steps]+[[at(a), "x", "reserved x"] for a, _ in calls])
            rows=[dict(started=at(a), ended=b and at(b), seconds=b and b-a) for a, b in calls]
            (self.folder/"commands.jsonl").write_text("".join(line if isinstance(line, str) else json.dumps(
                dict(id=line[0], command="x", event="end" if line[2] else "start", time=at(line[1]), phase=line[2]))
                +"\n" for line in lines))
            parts=split(events, rows, commands(self.folder))
            self.assertEqual(sum(sum(v.values()) if isinstance(v, dict) else v or 0 for v in parts.values()),
                             max(steps)-min(steps))
            return [*parts.values(), [row["seconds"] for row in rows]]
        a, b, c=(lambda second, phase=None, name=name: (name, second, phase) for name in "abc")
        for name, said, expected in (
                ("no log", told([0, 100], [(10, 40)]), [30, None, None, 70, [30]]),
                ("no log and nothing but a call", told([0, 30], [(0, 30)]), [30, None, None, 0, [30]]),
                ("no log and no end of the call", told([0, 100], [(10, None)]), [None, None, None, 100, [None]]),
                ("no log and two calls at once", told([0, 100], [(10, 60), (20, None)]),
                 [10, None, None, 90, [50, None]]),
                ("one command", told([0, 100], [(10, 40)], a(0), a(105, "plan")), [30, 70, {}, 0, [30]]),
                ("a command that made no call", told([0, 100], [], a(0), a(105, "plan")), [0, 100, {}, 0, []]),
                ("two commands", told([0, 50, 200], [(10, 40)], a(0), a(60, "plan"), b(150), b(200, "done")),
                 [30, 80, {"plan": 90}, 0, [30]]),
                ("a refused command in the gap", told([0, 50, 200], [(10, 40)], a(0), a(60, "plan"), b(100),
                                                      b(101, "plan"), c(150), c(200, "done")),
                 [30, 81, {"plan": 89}, 0, [30]]),
                ("a receipt whose time is lost", told([0, 60, 100], [(10, None)], a(0), a(100, "plan")),
                 [None, 50, None, 50, [None]]),
                ("a killed command", told([0, 50, 200], [(10, 40)], a(0), b(150), b(200, "done")),
                 [30, 70, None, 100, [30]]),
                ("killed after the receipt", told([0, 160, 200], [(10, 40)], a(0), b(150), b(200, "done")),
                 [30, 60, None, 110, [30]]),
                ("killed before the receipt", told([0, 155, 200], [(10, None)], a(0), b(150), b(200, "done")),
                 [None, 60, None, 140, [None]]),
                ("a recovered call after a kill", told([0, 160, 200], [(10, 152)], a(0), b(150), b(200, "done")),
                 [2, 58, None, 140, [None]]),
                ("a recovered call after an interruption", told([0, 160, 200], [(10, 152)], a(0), a(30, "review"),
                                                                b(150), b(200, "done")),
                 [22, 58, {"review": 120}, 0, [22]]),
                ("a command between a lost call and its recovery", told(
                    [0, 202, 210], [(10, 202)], a(0), a(30, "review"), c(90), c(150, "review"), b(200), b(210, "done")),
                 [22, 78, {"review": 110}, 0, [22]]),
                ("a killed command and a lost start", told([0, 160, 200], [(10, 40)], a(0), b(200, "done")),
                 [None, None, None, 200, [30]]),
                ("a killed command and a broken line", told([0, 160, 200], [(10, 40)], a(0), "{broken\n", b(180),
                                                            b(200, "done")), [None, 20, None, 180, [30]]),
                ("an older start, a command and an older recovery", told(
                    [0, 180, 200], [(10, 170)], a(100), a(120, "review")), [None, 20, None, 180, [None]]),
                # Version 1.5.1 leaves steps and no lines.
                ("an older start", told([0, 50, 200], [(10, 40)], b(150), b(200, "done")), [30, 50, None, 120, [30]]),
                ("an older start and a recovered call", told([0, 50, 200], [(10, 152)], b(150), b(200, "done")),
                 [2, 48, None, 150, [None]]),
                ("an older start and a recovery in one second", told([0, 50, 200], [(10, 150)], b(150), b(200, "done")),
                 [None, 50, None, 150, [None]]),
                ("a recovery that lost its start", told([0, 200], [(10, 200)], a(0), a(30, "review"), b(200, "done")),
                 [20, 10, None, 170, [None]]),
                ("an older command in the gap", told([0, 100, 110, 200], [(102, 107)], a(0), a(60, "plan"), b(150),
                                                     b(200, "done")), [5, 110, None, 85, [5]]),
                ("an older end", told([0, 50, 200], [(70, 90)], a(0), a(60, "plan")), [20, 60, None, 120, [20]]),
                # A doubt is no idle time.
                ("a broken line in the gap", told([0, 50, 200], [], a(0), a(60, "plan"), "{broken\n", b(150),
                                                  b(200, "done")), [0, 110, None, 90, []]),
                ("an end without a start", told([0, 50, 200], [], a(0), a(60, "plan"), c(100, "plan"), b(150),
                                                b(200, "done")), [0, 110, {"plan": 50}, 40, []]),
                ("two commands at once", told([0, 200], [], a(0), a(120, "plan"), b(100), b(200, "done")),
                 [0, 180, None, 20, []]),
                ("an end before its start", told([0, 50, 200], [], a(0), a(-5, "plan"), b(150), b(200, "done")),
                 [0, 100, None, 100, []])):
            self.assertEqual(said, expected, name)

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
