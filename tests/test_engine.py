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
from hakke.engine import Engine, binding, nonce, report, spent
from hakke.store import ROOT, Stop, create, load, locked, now, packets, read, save, stages, validate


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
        self.cfg["shinobi"]["effort"]="low"
        with self.assertRaises(Stop):
            validate(self.cfg)
        self.assertEqual(self.engine().s["models"]["shinobi"]["effort"], "xhigh")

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
