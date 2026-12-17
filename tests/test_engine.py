import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from musubi.engine import Engine, spent
from musubi.store import ROOT, Stop, create, load, locked, read, stages, validate


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        env = patch.dict(os.environ, MURAKUMO_HOME=str(self.base/"state"),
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

    def test_ids(self):
        for invalid in ("..", "../../other", "1", "0"*11+"/"):
            with self.assertRaises(Stop):
                load(self.repo, invalid)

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

    def test_approval_is_explicit(self):
        with self.assertRaises(Stop):
            self.engine().approve("invented")

    def test_installer(self):
        link = self.base/"claude/skills/murakumo"
        cmd = [sys.executable, ROOT/"install.py"]
        for _ in range(2):
            subprocess.run(cmd, capture_output=True, check=True)
        self.assertTrue(link.is_symlink())
        subprocess.run([sys.executable, link/"run.py", "--help"], check=True, capture_output=True)
        subprocess.run(cmd+["--uninstall"], capture_output=True, check=True)
        self.assertFalse(link.is_symlink())
        link.mkdir()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertTrue(link.is_dir())
