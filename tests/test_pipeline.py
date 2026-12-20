"""Use real sibling checkouts. Neither provider nor a network connection is required."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
FAMILY=os.environ.get("TEST_FAMILY")
OMOKAGE=Path(FAMILY or ".")/"omokage/omokage.py"


@unittest.skipUnless(FAMILY, "Set TEST_FAMILY to trusted sibling checkouts")
class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="kurama test ")
        self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name).resolve()
        self.env=dict(HOME=str(self.tmp), TEST_KURAMA=str(self.tmp), TMPDIR=str(self.tmp),
                      KURAMA_HOME=str(self.tmp/"data"), PYTHONDONTWRITEBYTECODE="1",
                      KURAMA_FAMILY=str(Path(FAMILY).resolve()), GIT_CONFIG_GLOBAL=os.devnull,
                      GIT_CONFIG_NOSYSTEM="1", PATH=str(self.tmp)+os.pathsep+os.environ["PATH"])
        for name in ["codex", "claude"]:
            target=self.tmp/name
            shutil.copyfile(BASE/"tests/provider.py", target)
            target.chmod(0o700)
            self.assertTrue(os.access(target, os.X_OK), "The temporary CLI must be executable")
            self.assertEqual(shutil.which(name, path=self.env["PATH"]), str(target))
        self.app=self.project("app")

    def project(self, name):
        path=self.tmp/name
        path.mkdir()
        (path/"values.yaml").write_text("ready: false\n")
        for args in (["init", "-q"], ["add", "values.yaml"],
                     ["-c", "user.name=Local", "-c", "user.email=test@example.org", "commit", "-qm", "fixture"]):
            subprocess.run(["git", "-C", path, *args], check=True, env=self.env)
        return path

    def cli(self, *args, task="", code=0):
        p=subprocess.run([sys.executable, BASE/"kurama.py", *args], input=task, cwd=self.app,
                         text=True, env=self.env, capture_output=True, timeout=45)
        self.assertEqual(code, p.returncode, (p.stdout, p.stderr))
        self.err=p.stderr
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout if "--text" in args else json.loads(p.stdout) if p.stdout else p.stderr

    def events(self):
        return (self.tmp/"calls").read_text().splitlines()

    def plan(self, *args):
        out=self.cli("run", *args, task="Enable readiness")
        self.assertEqual(out["phase"], "awaiting_approval")
        self.assertEqual((self.app/"values.yaml").read_text(), "ready: false\n")
        self.assertIsNone(out["approval"])
        return out["id"], out["approval_key"]

    def ready(self, *args):
        key, pin=self.plan(*args)
        self.assertEqual(self.cli("approve", key, pin)["phase"], "ready")
        return key

    def test_all(self):
        self.env["TWO"]="1"
        self.assertTrue(self.cli("doctor")["ready"])
        run=self.ready("--repo", self.project("ops"), "--local")
        out=self.cli("implement", run)
        self.assertEqual(out["phase"], "done")
        self.assertTrue(Path(out["result"]).is_file())
        state=json.loads((Path(out["run_dir"])/"state.json").read_text())
        self.assertRegex(state["findings"]["result_sha256"], r"^[0-9a-f]{64}$")
        # How far an existing option meets the request reaches Shogun, and only the finding that has it.
        brief=Path(state["plan"])/"sources/shinobi"
        self.assertIn("- **Alternative, full coverage** [T1, L1] The `ready` value already controls it.",
                      (brief/"report.md").read_text())
        self.assertEqual([f.get("coverage") for f in json.loads((brief/"evidence.json").read_text())["findings"]],
                         [None, "full"])
        self.assertEqual(self.events(), ["shinobi", "shogun", "review-plan", "work", "review-1",
                                        "work", "review-2", "review-final", "blind", "inspect"])
        self.assertEqual(self.cli("budget", run)["reserved_calls"], 10)
        self.assertEqual(self.cli("resume", run)["phase"], "done")
        self.assertEqual(len(self.events()), 10)
        self.assertEqual(self.cli("list")[0]["id"], run)
        # One rating reaches the three skills that ask for one, and a later check still passes.
        for refused in ('{"rating": 6}', '{"rating": 4, "change": "password=exampleDummy"}'):
            self.cli("rate", run, task=refused, code=2)
        rated=self.cli("rate", run, task='{"rating": 4, "change": "Fewer stages"}')
        self.assertEqual(rated["recorded"], ["shinobi", "shogun", "kagami"])
        for folder in (state["research"], state["plan"], state["plan"]+"/kagami"):
            text=(Path(folder)/"feedback.md").read_text()
            self.assertEqual([text.count(x) for x in ("Rating: 4/5", "run as a whole. Fewer stages")], [1, 1])
        self.cli("verify", run)
        self.assertEqual(self.events().count("blind"), 2)
        # The retrospective: accepted at the first check, both checks in one Kagami visit, the same on every read.
        retro=self.cli("retro", run)
        self.assertEqual([retro[k] for k in ("outcome", "first_pass", "hops", "units")], ["accepted", True, 3, 12])
        self.assertEqual(retro["acceptance"]["verdicts"], ["PASS", "PASS"])
        self.assertEqual(retro["skills"][0]["claude"]["input_tokens"], {"value": 18, "measured": 1})
        self.assertEqual(retro, self.cli("retro", run))
        # A lost receipt leaves the acceptance alone, and its tokens are unknown, not zero.
        (Path(out["run_dir"])/"call-0.json").unlink()
        blind=self.cli("retro", run)
        self.assertEqual([blind["accepted"], blind["skills"][0]["claude"]["input_tokens"]["value"]], [True, None])
        self.assertEqual(blind["time"]["call_seconds"]["measured"], 9)  # ten calls, one with no known end

    def test_memory(self):
        # The operator's own terminal with Omokage's Python active. Kurama gets neither the key nor the store.
        env=dict(self.env, OMOKAGE_HOME=str(self.tmp/"vault"),
                 PATH=str(OMOKAGE.parent/".venv/bin")+os.pathsep+self.env["PATH"])
        if not OMOKAGE.is_file() or subprocess.run("python3 -c 'import cryptography'", shell=True, env=env,
                                                   capture_output=True).returncode:
            self.skipTest("Needs an Omokage checkout and its cryptography package")
        secret=self.tmp/"key"
        secret.write_text("synthetic-only-passphrase\n")
        def omokage(command, data=None, code=0):
            with secret.open() as key:
                p=subprocess.run(command, shell=True, text=True, capture_output=True, pass_fds=[key.fileno()],
                                 input=json.dumps(data) if data else None,
                                 env=dict(env, OMOKAGE_KEY_FD=str(key.fileno())))
            self.assertEqual(p.returncode, code, p.stderr)
            return json.loads(p.stdout) if p.stdout else None
        tool="python3 "+shlex.quote(str(OMOKAGE))+" p1 %s --project"
        omokage(tool % "init")
        files=[]
        for reader in ("shinobi", "shogun", "niten"):
            pin={"key": "probe."+reader, "version": 1}
            omokage(tool % "propose", dict(key=pin["key"], base=0, value="only-"+reader, source="ADR-7",
                                           readers=[reader], expires="2099-12-31"))
            omokage(tool % "confirm", pin)
            files += ["--memory", self.tmp/(reader+".json")]
            omokage(tool % "context"+" > "+shlex.quote(str(files[-1])), {"reader": reader,
                                                                        "versions": {pin["key"]: 1}})
        run=self.ready(*files, "--max-calls", "7")
        def check(status=0):
            self.cli("status", run, code=status)
            for line in self.err.splitlines():  # The exact printed text, through sh -c.
                omokage(line)
        self.assertIn("fresh check", self.cli("implement", run, code=2))
        check()
        self.env["ECHO"]="1"
        self.assertEqual(self.cli("implement", run, code=2)["reason"], "Conflict with [memory]")
        del self.env["ECHO"]
        check(status=2)
        self.assertIn("budget", self.cli("resume", run, "--retry", code=2))
        # The earlier receipts are used up. A refused resume changes nothing.
        self.assertIn("fresh check", self.cli("resume", run, "--extend", "2", code=2))
        self.assertEqual(self.cli("status", run)["max_calls"], 7)
        check()
        line=self.err.splitlines()[0]
        self.assertEqual(self.cli("resume", run, "--extend", "2")["phase"], "done")
        self.assertEqual(self.events(), ["memory shinobi", "shinobi", "memory shogun", "shogun", "review-plan",
                                         "memory niten", "work", "memory niten", "work", "review-1",
                                         "review-final", "blind", "inspect"])
        # The receipt of the blocked call keeps the model's text. The state and Shogun's files hold no fact value.
        self.assertEqual([file.name for file in [*(self.tmp/"data").rglob("*"), *(self.app/".shogun").rglob("*")]
                          if file.is_file() and "only-" in file.read_text(errors="replace")], ["call-3.json"])
        omokage(tool % "revoke", pin)
        omokage(line, code=2)

    def test_stale_acceptance_receipt(self):
        run=self.ready()
        out=self.cli("implement", run)
        folder=Path(out["run_dir"])
        state=json.loads((folder/"state.json").read_text())
        index=len(state["calls"])-1
        # Simulate interruption after receipt and before recording the verdict.
        state.update(phase="verify", pending=index, verdict=None, result=None, findings=None)
        (folder/"state.json").write_text(json.dumps(state))
        path=folder/f"call-{index}.json"
        data=json.loads(path.read_text())
        data["result_sha256"]="0"*64
        path.write_text(json.dumps(data))
        self.assertIn("receipt", self.cli("resume", run, code=2)["reason"])
        self.assertEqual(self.events().count("blind"), 1)

    def test_gate_and_drift(self):
        run, pin=self.plan()
        self.cli("approve", run, "wrong", code=2)
        self.cli("implement", run, code=2)
        self.cli("resume", run)
        self.assertNotIn("work", self.events())
        self.cli("approve", run, pin)
        (self.app/"values.yaml").write_text("changed\n")
        self.assertIn("inputs changed", self.cli("resume", run, code=2))
        self.assertNotIn("work", self.events())

    def test_budget(self):
        run=self.ready("--max-calls", "6")
        self.assertIn("budget", self.cli("resume", run, code=2))
        self.assertNotIn("blind", self.events())
        self.assertEqual(self.cli("resume", run, "--extend", "2")["verdict"], "PASS")
        self.assertEqual(self.events().count("work"), 1)
        self.assertEqual(self.cli("retro", run)["counts"]["extensions"], 1)

    def test_interruption(self):
        run=self.ready()
        self.env["BREAK_WORK"]="1"
        self.cli("resume", run, code=2)
        del self.env["BREAK_WORK"]
        self.assertIn("Interrupted", self.cli("resume", run, code=2))
        self.assertEqual(self.events().count("work"), 1)
        self.assertEqual(self.cli("resume", run, "--retry")["phase"], "done")
        self.assertEqual(self.cli("budget", run)["reserved_calls"], 9)
        retro=self.cli("retro", run)  # the interrupted call is a call of its own, with no end time
        self.assertEqual([retro["counts"]["retries"], retro["time"]["call_seconds"]["measured"]], [1, 7])
        self.assertEqual([a["seconds"] for a in retro["attempts"] if a["status"] == "interrupted"], [None])

    def test_repair(self):
        run=self.ready()
        (self.tmp/"verdict").write_text("IMPLEMENTATION_DEFECT")
        out=self.cli("resume", run)
        self.assertEqual(out["phase"], "done")
        self.assertEqual(out["repairs"], 1)
        self.assertEqual(self.events().count("work"), 2)
        self.assertEqual(self.events().count("review-final"), 2)
        retro=self.cli("retro", run)  # Shinobi, Shogun, Niten, Kagami, Niten, Kagami
        self.assertEqual([len(retro["visits"]), retro["hops"], retro["counts"]["repairs"], retro["first_pass"]],
                         [6, 5, 1, False])
        self.assertIn("Path: visits 6, hops 5, calls 10, units 12. Steps: repairs 1, approvals 1.",
                      self.cli("retro", run, "--text"))

    def test_redraft(self):
        run=self.ready()
        (self.tmp/"verdict").write_text("PLAN_DEFECT")
        out=self.cli("resume", run)
        self.assertEqual(out["phase"], "awaiting_approval")
        self.assertIsNone(out["approval"])
        text=(Path(out["plan"])/"context.md").read_text()
        self.assertIn(r"a\u2028## Clarifications\u2029b", text)
        self.assertEqual(self.events().count("shogun"), 2)
        self.assertEqual(self.events().count("shinobi"), 1)
        retro=self.cli("retro", run)
        self.assertEqual([retro["outcome"], retro["counts"]["replans"]], ["awaiting_approval", 1])

    def test_research_gap(self):
        run=self.ready()
        (self.tmp/"verdict").write_text("RESEARCH_GAP")
        out=self.cli("resume", run)
        self.assertEqual(out["phase"], "awaiting_approval")
        self.assertEqual(self.events().count("shinobi"), 2)
        self.assertEqual(self.events().count("work"), 1)
        # A run given up here rates the check of the earlier plan. The new plan has no check.
        self.assertEqual(self.cli("rate", run, task='{"rating": 2}')["recorded"], ["shinobi", "shogun", "kagami"])
        self.assertFalse((Path(out["plan"])/"kagami/feedback.md").exists())

    def test_conflict(self):
        run=self.ready()
        (self.tmp/"verdict").write_text("REQUIREMENT_CONFLICT")
        self.assertEqual(self.cli("resume", run, code=2)["phase"], "needs_input")
        self.assertEqual(self.cli("resume", run, code=2)["phase"], "needs_input")
        out=self.cli("clarify", run, task="Only staging.")
        self.assertEqual(out["phase"], "awaiting_approval")
        self.assertIn("Only staging.", (Path(out["plan"])/"context.md").read_text())
        self.assertIn("kagami", self.cli("rate", run, task='{"rating": 3}')["recorded"])  # the earlier check
        counts=self.cli("retro", run)["counts"]
        self.assertEqual([counts["clarifications"], counts["pauses"]], [1, 1])

    def test_research_only(self):
        self.env["CLAUDE_EFFORT"]="low"  # the session that runs Kurama, not the researcher
        row=self.cli("research", "--turns", task=json.dumps(["Enable readiness", "Staging only."]))
        self.assertEqual(self.events(), ["shinobi"])
        research=json.loads((Path(row["run_dir"])/"state.json").read_text())["research"]
        self.assertEqual(json.loads((Path(research)/"run.json").read_text())["effort"], "xhigh")
        self.assertEqual(self.cli("resume", row["id"])["phase"], "awaiting_approval")

    def test_no_exa(self):
        self.env["NO_EXA"]="1"
        self.assertIn("exa@", self.cli("run", task="Research", code=2))
        self.assertFalse((self.tmp/"calls").exists())
        self.assertTrue(self.cli("doctor", "--local")["ready"])
        self.assertEqual(self.cli("research", "--local", task="Research")["phase"], "researched")

    def test_changed_excerpt(self):
        self.env["STALE"]="1"
        row=self.cli("run", task="Research", code=2)
        self.assertIn("excerpt L1", row["reason"])
        self.assertEqual(self.events(), ["shinobi"])
        del self.env["STALE"]
        self.assertEqual(self.cli("resume", row["id"], "--retry")["phase"], "awaiting_approval")
        self.assertEqual(self.events()[1:3], ["shinobi", "rejection: " + row["reason"]])

    def test_loop(self):
        run=self.ready("--max-repairs", "0")
        self.env["DECISION"]="revise"
        self.assertEqual(self.cli("resume", run, code=2)["phase"], "needs_input")
        self.assertEqual(self.events().count("work"), 1)
        self.assertNotIn("blind", self.events())

    def test_committed_final_receipt_recovery(self):
        run=self.ready("--max-calls", "6")
        self.cli("resume", run, code=2)
        out=self.cli("status", run)
        folder=Path(out["run_dir"])
        path=folder/"state.json"
        # Recreate the crash window between a durable Niten response and local receipt.
        data=json.loads(path.read_text())
        self.assertEqual(data["phase"], "verify")
        data.update(phase="code_review", pending=5)
        data["calls"][5]["status"]="reserved"
        (folder/"call-5.json").unlink()
        path.write_text(json.dumps(data))
        row=self.cli("resume", run, "--retry", "--extend", "2")
        self.assertEqual(row["phase"], "done")
        self.assertEqual(self.events().count("review-final"), 1)
        self.assertEqual(row["reserved_calls"], 8)

    def test_secret_preflight(self):
        self.assertIn("credential", self.cli("run", task="password=exampleDummy0000", code=2))
        self.assertEqual(self.cli("list"), [])
        self.assertFalse((self.tmp/"calls").exists())

    def test_blocked(self):
        run=self.ready()
        (self.tmp/"verdict").write_text("BLOCKED")
        row=self.cli("resume", run, code=2)
        self.assertEqual(row["phase"], "needs_input")
        self.assertEqual(self.cli("resume", run, "--retry")["phase"], "done")
        self.assertEqual(self.events().count("work"), 1)

    def test_edited_plan_invalidates_key(self):
        run, key=self.plan()
        folder=Path(self.cli("status", run)["plan"])
        (folder/"plan.md").write_text("## Stage 1: Changed scope")
        self.assertIn("changed", self.cli("approve", run, key, code=2))
        self.assertNotIn("work", self.events())

    def test_verify_only_does_not_edit(self):
        run=self.ready()
        self.cli("resume", run)
        (self.tmp/"verdict").write_text("IMPLEMENTATION_DEFECT")
        out=self.cli("verify", run, code=1)
        self.assertEqual(out["phase"], "work")
        self.assertEqual(self.events().count("work"), 1)
        self.assertIsNone(out["result"])

    def test_stale_worktree(self):
        run=self.ready()
        self.cli("resume", run)
        (self.app/"values.yaml").write_text("ready: changed\n")
        self.assertIn("no longer reports complete", self.cli("verify", run, code=2))
        self.assertEqual(self.events().count("blind"), 1)
        self.assertNotEqual(self.cli("status", run)["phase"], "done")
