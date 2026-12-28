"""Use real sibling checkouts. Neither provider nor a network connection is required."""
import contextlib
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from hakke.cli import main
from hakke.store import atomic, create, locked

BASE=Path(__file__).resolve().parents[1]
FAMILY=os.environ.get("TEST_FAMILY")
OMOKAGE=Path(FAMILY or ".")/"omokage/omokage.py"


class Killed(BaseException):
    """The process ended at once. The test takes the end line back that a killed command never writes."""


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

    def shop(self):
        """A function, a second name for it and a caller that never spells the first name."""
        for name, text in (("money.py", "def settle(cents):\n    return round(cents / 5) * 5\n"),
                           ("pricing.py", "from .money import settle as cash_amount\n"),
                           ("refunds.py", "from .pricing import cash_amount\n\n\ndef refund(cents):\n"
                                          "    return cash_amount(cents)\n"), ("__init__.py", "")):
            (self.app/"shop").mkdir(exist_ok=True)
            (self.app/"shop"/name).write_text(text)
        for args in (["add", "shop"], ["-c", "user.name=Local", "-c", "user.email=test@example.org", "commit",
                                       "-qm", "shop"]):
            subprocess.run(["git", "-C", self.app, *args], check=True, env=self.env)
        self.env["ASK"]="settle"

    def cited(self, run):
        """The local lines of the sealed brief, and the graph record of each research call."""
        state=json.loads((Path(self.cli("status", run)["run_dir"])/"state.json").read_text())
        index=json.loads((Path(state["report"]).with_name("evidence.json")).read_text())
        return ({f"{v['path']}:{v['start']}" for v in index["sources"].values() if v["kind"] == "local"},
                [row["graph"] for row in self.cli("retro", run)["attempts"] if row["skill"] == "shinobi"],
                sorted(path.name for path in Path(state["research"]).parent.iterdir()))

    def cli(self, *args, task="", code=0):
        p=subprocess.run([sys.executable, BASE/"kurama.py", *args], input=task, cwd=self.app,
                         text=True, env=self.env, capture_output=True, timeout=45)
        self.assertEqual(code, p.returncode, (p.stdout, p.stderr))
        self.err=p.stderr
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout if "--text" in args else json.loads(p.stdout) if p.stdout else p.stderr

    def timed(self, *args, task="", code=0, die=None):
        """A command in this process, by a clock that only the test moves: a minute for each call of a model, three
        seconds of Hakke after it and two after the first saved step of a run. `die` is (error, number of the call, is
        its receipt written?)."""
        error, number, written=die or (None, None, None)
        def receipt(path, data):
            if not path.name.startswith("call-"):
                return atomic(path, data)
            self.time+=60
            last=path.name == f"call-{number}.json"
            if not last or written:
                atomic(path, data)
                os.utime(path, (self.time, self.time))
            if last:
                raise error
            self.time+=3
        def created(*given):
            folder=create(*given)
            self.time+=2
            return folder
        stamp=lambda: datetime.fromtimestamp(self.time, timezone.utc).isoformat(timespec="seconds")
        out, here, mask=io.StringIO(), os.getcwd(), os.umask(0o077)
        os.chdir(self.app)
        try:
            with patch.dict(os.environ, self.env, clear=True), patch("sys.stdin", io.StringIO(task)), \
                    patch("hakke.engine.atomic", receipt), patch("hakke.engine.now", stamp), \
                    patch("hakke.store.now", stamp), patch("hakke.cli.now", stamp), \
                    patch("hakke.cli.create", created), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(main(list(args)), code, said)
        except Killed:
            log=next((self.tmp/"data").glob("*/runs/*/commands.jsonl"))
            log.write_text("".join(log.read_text().splitlines(True)[:-1]))
        finally:
            os.chdir(here)
            os.umask(mask)
        return json.loads(out.getvalue()) if out.getvalue() else None

    def parts(self, run):
        """The split of a run. Its parts add up, and a second read says the same."""
        data=self.cli("retro", run)
        time=data["time"]
        self.assertEqual(sum(sum(v.values()) if isinstance(v, dict) else v or 0 for v in time["parts"].values()),
                         time["wall_seconds"])
        self.assertEqual(self.cli("retro", run), data)
        return [*time["parts"].values(), list((time["commands"] or {}).values())], data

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
        # Full coverage alone still needs an edit here: no pause before the plan, and the checkpoint shows it.
        self.assertEqual([[row[k] for k in ("finding", "coverage", "no_change", "current", "sources")]
                          for row in out["existing"]], [[2, "full", False, False, ["1:values.yaml:1-1"]]])
        self.cli("stop", run, code=2)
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
        # Hakke's two Claude calls keep the model that the reply names. A receipt of an earlier version has none.
        named=lambda data: [row["reported_models"] for row in data["attempts"] if "reported_models" in row]
        self.assertEqual(named(retro), [["claude-opus-5-6"]]*3)  # the researcher and two stages
        receipt=Path(out["run_dir"])/"call-0.json"
        receipt.write_text(json.dumps({k:v for k, v in json.loads(receipt.read_text()).items() if k != "models"}))
        self.assertEqual(named(self.cli("retro", run)), [None]+[["claude-opus-5-6"]]*2)
        # A lost receipt leaves the acceptance alone, and its tokens are unknown, not zero.
        receipt.unlink()
        blind=self.cli("retro", run)
        self.assertEqual([blind["accepted"], blind["skills"][0]["claude"]["input_tokens"]["value"]], [True, None])
        self.assertEqual([named(blind), named(self.cli("budget", run))], [[None]+[["claude-opus-5-6"]]*2]*2)
        self.assertEqual(blind["time"]["call_seconds"]["measured"], 9)  # ten calls, one with no known end

    def test_time_split(self):
        night=8*3600
        self.time=1_760_000_000  # before any file time of this test
        out=self.timed("research", "--local", task="Enable readiness")
        run, folder=out["id"], Path(out["run_dir"])
        self.assertEqual(self.parts(run)[0], [60, 5, {}, 0, [1, 0]])
        self.time+=100
        out=self.timed("resume", run)
        self.assertEqual(self.parts(run)[0], [180, 11, {"researched": 100}, 0, [2, 0]])
        # The night between the plan and the approval.
        self.time+=night
        self.timed("approve", run, out["approval_key"])
        self.assertEqual(self.timed("implement", run)["phase"], "done")
        paused={"researched": 100, "awaiting_approval": night}
        self.assertEqual(self.parts(run)[0], [420, 23, paused, 0, [4, 0]])
        self.assertIn("Split: calls 7m 00s, Hakke 23s, idle 481m 40s (researched 1m 40s, awaiting_approval 480m 00s), "
                      "unattributed 0s. Commands: 4, 0 without an end.", self.cli("retro", run, "--text"))
        self.time+=200
        self.timed("verify", run)
        said, data=self.parts(run)
        self.assertEqual(said, [480, 26, {**paused, "done": 200}, 0, [5, 0]])
        # The commands that only read leave no line.
        lines=(folder/"commands.jsonl").read_text()
        for name in ("status", "budget", "retro"):
            self.cli(name, run)
        self.cli("list")
        self.assertEqual((folder/"commands.jsonl").read_text(), lines)
        # A run of 1.5.1 has no log. Every other field is as before.
        (folder/"commands.jsonl").rename(self.tmp/"log")
        said, older=self.parts(run)
        self.assertEqual(said, [480, None, None, 26+100+night+200, []])
        self.assertIn("Split: calls 8m 00s, Hakke ?, idle ?, unattributed 485m 26s. Commands: ?.",
                      self.cli("retro", run, "--text"))
        for row in (data, older):
            row["time"]={key: row["time"][key] for key in ("wall_seconds", "call_seconds")}
        self.assertEqual(older, data)
        # A copy has other file times, so no call has a known end. A lost receipt is the same, for one call. The verdict
        # stays, also without the receipt of the last check.
        (self.tmp/"log").rename(folder/"commands.jsonl")
        for path in (folder/"call-3.json", folder/"call-7.json"):
            moved=path.rename(self.tmp/path.name)
            said, data=self.parts(run)
            self.assertEqual([said, data["verdict"], data["accepted"]],
                             [[420, 23, {**paused, "done": 200}, 63, [5, 0]], "PASS", True])
            moved.rename(path)
        shutil.copytree(folder, self.tmp/"copy", copy_function=shutil.copyfile)
        shutil.rmtree(folder)
        (self.tmp/"copy").rename(folder)
        self.assertEqual(self.parts(run)[0], [None, 2, {**paused, "done": 200}, 8*63, [5, 0]])

    def test_time_split_budget(self):
        self.time=1_760_000_000
        out=self.timed("run", "--local", "--max-calls", "6", task="Enable readiness")
        night=8*3600
        self.time+=night
        self.timed("approve", out["id"], out["approval_key"])
        self.timed("implement", out["id"], code=2)
        copied=self.time+100
        self.time+=500
        # The log cannot be written any more, and the command still runs.
        log=Path(out["run_dir"])/"commands.jsonl"
        self.assertEqual(self.timed("resume", out["id"], "--extend", "2")["verdict"], "PASS")
        paused={"awaiting_approval": night, "verify": 500}
        self.assertEqual(self.parts(out["id"])[0], [420, 23, paused, 0, [4, 0]])
        # The same run, had its folder been copied before it went on: the first six receipts have the time of the copy.
        kept={path: path.stat().st_mtime for path in log.parent.glob("call-[0-5].json")}
        for path in kept:
            os.utime(path, (copied, copied))
        self.assertEqual(self.parts(out["id"])[0], [60, 5, paused, 6*63, [4, 0]])
        for path, time in kept.items():
            os.utime(path, (time, time))
        log.unlink()
        log.mkdir()
        self.time+=500
        self.timed("verify", out["id"], code=2)  # the budget again
        self.timed("resume", out["id"], "--extend", "2")
        said, data=self.parts(out["id"])
        self.assertEqual([said, data["verdict"]], [[480, None, None, 26+night+1000, []], "PASS"])

    def test_time_split_interrupted(self):
        night=8*3600
        self.time=1_760_000_000
        out=self.timed("run", "--local", task="Enable readiness")
        run, base=out["id"], self.tmp/"data"
        self.timed("approve", run, out["approval_key"])
        # From the same approved run each time: the call that ends the command, and what the next command finds.
        saved, app=self.tmp/"saved", self.tmp/"saved-app"
        shutil.copytree(base, saved, copy_function=shutil.copy2)
        shutil.copytree(self.app, app, copy_function=shutil.copy2, symlinks=True)
        begin=self.time
        for name, die, code, resume, expected, seconds in (
                # The work ran for a minute that nobody recorded. It runs again.
                ("killed before the receipt", (Killed(), 3, False), 0, ["--retry"],
                 [420, 23, None, 60+night, [4, 1]], [60, 60, 60, None, 60, 60, 60, 60]),
                ("killed after the receipt", (Killed(), 3, True), 0, [],
                 [420, 20, None, night, [4, 1]], [60]*7),
                # Niten kept its review, and Hakke lost it. The recovery takes the minute of this clock for a receipt.
                ("a recovered review", (Killed(), 5, False), 0, ["--retry"],
                 [420, 23, None, 60+night, [4, 1]], [60]*5+[None, 60]),
                ("a recovered review after Ctrl-C", (KeyboardInterrupt(), 5, False), 130, ["--retry"],
                 [480, 23, {"code_review": 2*night}, 0, [5, 0]], [60]*5+[120, 60])):
            for kept, place in ((saved, base), (app, self.app)):
                shutil.rmtree(place)
                shutil.copytree(kept, place, copy_function=shutil.copy2, symlinks=True)
            self.time=begin
            self.timed("implement", run, code=code, die=die)
            self.time+=night
            if code:  # a command that adds a step between the lost call and its recovery
                self.timed("resume", run, "--extend", "1", code=2)
                self.time+=night
            self.assertEqual(self.timed("resume", run, *resume)["phase"], "done", name)
            said, data=self.parts(run)
            self.assertEqual([said, [row["seconds"] for row in data["attempts"]]], [expected, seconds], name)

    def test_reuse_stop(self):
        self.env["REUSE"]="1"
        out=self.cli("run", task="Is readiness configurable?")
        # The brief says that nothing needs to change: stop before the plan calls and show the option.
        self.assertEqual([out["phase"], self.events(), out["plan"]], ["researched", ["shinobi"], None])
        row,=out["existing"]
        self.assertEqual([row[k] for k in ("finding", "coverage", "no_change", "current", "refs", "sources")],
                         [2, "full", True, True, ["T1", "L1"], ["1:values.yaml:1-1"]])
        self.assertEqual([row["claim"], row["impact"]], ["The `ready` value already controls it.",
                                                        "Change one value. Check: read values.yaml."])
        self.assertIn(f"stop {out['id']}: nothing was changed and nothing is accepted", out["next"])
        run=out["id"]
        for refused in (["approve", run, "key"], ["implement", run], ["verify", run]):
            self.cli(*refused, code=2)
        # A cited file that changed after the seal, then a sealed report that changed: no recommendation.
        (self.app/"values.yaml").write_text("ready: maybe\n")
        self.assertEqual(self.cli("status", run)["existing"][0]["current"], False)
        self.assertIn("Do not rely on it", self.cli("status", run)["next"])
        (self.app/"values.yaml").write_text("ready: false\n")
        self.assertEqual(self.cli("status", run)["existing"][0]["current"], True)
        report=Path(out["report"])
        sealed=report.read_text()
        report.write_text(sealed+"edited\n")
        self.assertEqual([self.cli("status", run)["existing"][0]["current"], "Do not rely" in
                          self.cli("status", run)["next"]], [None, True])
        report.write_text(sealed)
        stopped=self.cli("stop", run)
        self.assertEqual([stopped["phase"], stopped["verdict"], stopped["result"]], ["stopped", None, None])
        self.assertIn("Nothing is accepted", stopped["next"])
        self.assertEqual([self.events(), (self.app/"values.yaml").read_text(), (self.app/".shogun").exists()],
                         [["shinobi"], "ready: false\n", False])
        retro=self.cli("retro", run)
        self.assertEqual([retro[k] for k in ("outcome", "accepted", "reuse_offered", "units")],
                         ["stopped", False, True, 1])
        self.assertEqual(retro["counts"]["stops"], 1)
        self.assertIn("Run "+run+": stopped. Verdict: none.", self.cli("retro", run, "--text"))
        for refused in (["approve", run, "key"], ["implement", run], ["verify", run], ["stop", run]):
            self.cli(*refused, code=2)
        self.assertEqual([self.cli("resume", run)["phase"], self.events()], ["stopped", ["shinobi"]])
        self.assertEqual(self.cli("rate", run, task='{"rating": 5}')["recorded"], ["shinobi"])
        # A new message reopens the run. The new brief waits once more, and `resume` plans anyway.
        again=self.cli("clarify", run, task="Staging only.")
        self.assertEqual([again["phase"], self.events()], ["researched", ["shinobi", "shinobi"]])
        plan=self.cli("resume", run)
        self.assertEqual([plan["phase"], plan["existing"][0]["no_change"]], ["awaiting_approval", True])
        self.assertIn("approve "+run, plan["next"])
        self.assertEqual(self.cli("stop", run)["phase"], "stopped")
        self.assertEqual(self.cli("retro", run)["counts"]["stops"], 2)
        self.assertNotIn("work", self.events())

    def test_reuse_then_delivery(self):
        # The same brief, and a user who wants the change anyway: the usual approval and delivery, then no stop.
        self.env["REUSE"]="1"
        run=self.cli("plan", task="Enable readiness")["id"]
        out=self.cli("resume", run)
        self.cli("approve", run, out["approval_key"])
        self.assertEqual(self.cli("implement", run)["phase"], "done")
        self.cli("stop", run, code=2)
        retro=self.cli("retro", run)
        self.assertEqual([retro["outcome"], retro["counts"]["stops"], retro["reuse_offered"]], ["accepted", 0, True])

    def test_reuse_after_implementation(self):
        # The run has built, a new message restarts research, and the new brief says that nothing needs to change.
        # Its edits are still there: no pause, no offer to stop and no word that nothing was changed.
        self.env["REUSE"]="1"
        run=self.cli("run", task="Enable readiness")["id"]
        out=self.cli("resume", run)
        self.assertTrue(out["can_stop"])
        self.cli("approve", run, out["approval_key"])
        (self.tmp/"verdict").write_text("REQUIREMENT_CONFLICT")
        self.assertEqual(self.cli("implement", run, code=2)["phase"], "needs_input")
        self.assertEqual((self.app/"values.yaml").read_text(), "ready: true\n")
        out=self.cli("clarify", run, task="Staging only.")
        self.assertEqual([out["phase"], out["can_stop"], out["existing"][0]["no_change"]],
                         ["awaiting_approval", False, True])
        self.assertIn("has already built", out["next"])
        self.assertNotIn("stop "+run, out["next"])
        self.assertIn("before any implementation", self.cli("stop", run, code=2))

    def test_old_brief(self):
        # A brief without `coverage` and a run of 1.4.0: nothing to show, and the run goes on as before.
        self.env.update(OLD="1", REUSE="1")
        run, key=self.plan()
        folder=Path(self.cli("status", run)["run_dir"])
        state=json.loads((folder/"state.json").read_text())
        self.assertIsNone(state.pop("reuse"))
        (folder/"state.json").write_text(json.dumps(state))
        receipt=json.loads((folder/"call-0.json").read_text())
        del receipt["graph"], receipt["data"]["reuse"]
        (folder/"call-0.json").write_text(json.dumps(receipt))
        self.assertEqual([self.cli("status", run)["existing"], self.cli("retro", run)["attempts"][0]["graph"]],
                         [[], None])
        self.cli("approve", run, key)
        out=self.cli("implement", run)
        self.assertEqual([out["phase"], out["existing"], self.cli("retro", run)["reuse_offered"]],
                         ["done", [], False])

    def test_graph(self):
        self.shop()
        row=self.cli("research", "--local", task="Round cash to 10 cents in settle. Who gets the amount?")
        run=row["id"]
        cited, asked, runs=self.cited(run)
        # The tool answered from Shinobi's graph, the brief cites the caller, and only the sealed run is left.
        self.assertEqual([self.events(), asked, len(runs)], [["shinobi", "graph ok"],
                                                             [{"questions": 1, "answered": 1}], 1])
        self.assertLessEqual({"shop/pricing.py:1", "shop/refunds.py:5"}, cited)
        self.assertIn("Graph: 1 questions, 1 answered, in 1 research calls with the tool.",
                      self.cli("retro", run, "--text"))
        self.assertTrue(self.cli("doctor", "--local")["graph"])
        # No graph text reaches the plan's inputs or Kagami's blind turn: the double checks the prompt.
        out=self.cli("resume", run)
        self.cli("approve", run, out["approval_key"])
        self.assertEqual(self.cli("implement", run)["phase"], "done")
        self.assertEqual(self.events().count("blind"), 1)
        plan=Path(out["plan"])
        self.assertFalse([path.name for path in (plan/"task.md", plan/"context.md")
                          if "graph" in path.read_text().lower()])

    def test_graph_off(self):
        self.shop()
        self.env["SHINOBI_GRAPH"]="off"
        row=self.cli("research", "--local", task="Round cash to 10 cents in settle. Who gets the amount?")
        cited, asked, runs=self.cited(row["id"])
        self.assertEqual([self.events(), asked, len(runs)], [["shinobi"], [None], 1])
        self.assertLessEqual({"shop/pricing.py:1", "shop/refunds.py:5"}, cited)
        self.assertFalse(self.cli("doctor", "--local")["graph"])
        self.assertFalse((Path(row["run_dir"])/"graph.jsonl").exists())
        # Claude Code loads no tool server in safe mode, so Hakke does not announce the tool there.
        self.env.update(SHINOBI_GRAPH="on", CLAUDE_CODE_SAFE_MODE="1")
        self.assertFalse(self.cli("doctor", "--local")["graph"])
        row=self.cli("research", "--local", task="Who gets the amount?")
        self.assertEqual([self.events()[1:], self.cited(row["id"])[1]], [["shinobi"], [None]])

    def test_graph_fails(self):
        self.shop()
        self.env["BREAK_GRAPH"]="1"
        # The tool cannot start Shinobi: the answer says so and the ordinary search finds the caller. The run goes
        # through approval, delivery and Kagami's blind turn, whose prompt the double checks.
        run, key=self.plan("--local")
        cited, asked, runs=self.cited(run)
        self.assertEqual([self.events()[:2], asked], [["shinobi", "graph unavailable"],
                                                      [{"questions": 1, "answered": 0}]])
        self.assertLessEqual({"shop/pricing.py:1", "shop/refunds.py:5"}, cited)
        self.cli("approve", run, key)
        self.assertEqual([self.cli("implement", run)["phase"], self.events().count("blind")], ["done", 1])

    def test_graph_fails_then_off(self):
        self.shop()
        self.env.update(BREAK_GRAPH="1", STALE="1")
        # The tool fails and the brief is refused for another reason, a line that changed after it was read.
        row=self.cli("run", "--local", task="Round cash to 10 cents in settle. Who gets the amount?", code=2)
        self.assertIn("excerpt L1", row["reason"])
        self.assertEqual(self.events(), ["shinobi", "graph unavailable"])
        # The same run goes on with the graph switched off.
        del self.env["STALE"]
        self.env["SHINOBI_GRAPH"]="off"
        out=self.cli("resume", row["id"], "--retry")
        cited, asked, runs=self.cited(row["id"])
        self.assertEqual([out["phase"], asked], ["awaiting_approval", [{"questions": 1, "answered": 0}, None]])
        self.assertEqual(self.events()[2:4], ["shinobi", "rejection: "+row["reason"]])
        self.assertLessEqual({"shop/pricing.py:1", "shop/refunds.py:5"}, cited)

    def test_graph_changed_line(self):
        self.shop()
        self.env["STALE"]="1"
        # A line changed between the answer and the pin: the brief is refused and the retry asks again.
        row=self.cli("run", "--local", task="Round cash to 10 cents in settle. Who gets the amount?", code=2)
        self.assertIn("excerpt L1", row["reason"])
        del self.env["STALE"]
        self.assertEqual(self.cli("resume", row["id"], "--retry")["phase"], "awaiting_approval")
        cited, asked, runs=self.cited(row["id"])
        # Two Shinobi runs are left, the refused brief and the sealed one, and no probe of the tool.
        self.assertEqual([asked, len(runs)], [[{"questions": 1, "answered": 1}]*2, 2])
        self.assertEqual(self.events()[:5], ["shinobi", "graph ok", "shinobi", "rejection: "+row["reason"],
                                             "graph ok"])
        self.assertIn("shop/refunds.py:5", cited)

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
        folder=Path(self.cli("status", run)["run_dir"])
        before=[(folder/name).read_bytes() for name in ("state.json", "commands.jsonl")]
        self.cli("approve", run, "wrong", code=2)
        self.cli("implement", run, code=2)
        # A refused command leaves two log lines and no saved step, so a memory check made before it still counts.
        after=[(folder/name).read_bytes() for name in ("state.json", "commands.jsonl")]
        self.assertEqual([after[0], after[1].count(b"\n")-before[1].count(b"\n")], [before[0], 4])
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

    def test_signals(self):
        """Ctrl-C, SIGTERM and a closed terminal stop the lead before Kurama ends, and a second signal changes nothing.
        The call stays reserved, and only `--retry` repeats it."""
        INT, TERM, HUP=signal.SIGINT, signal.SIGTERM, signal.SIGHUP
        for name, usual in ((INT, signal.default_int_handler), (TERM, signal.SIG_DFL), (HUP, signal.SIG_DFL)):
            # A suite started with `&` or `nohup` would hand down others.
            self.addCleanup(signal.signal, name, signal.signal(name, usual))
        run=self.ready()
        lead, noted=self.tmp/"lead", self.tmp/"noted"
        def wait(file):
            end=time.time()+10
            while not file.exists():
                self.assertLess(time.time(), end, f"No {file.name}")
                time.sleep(.01)
        def begin(*args, **streams):
            for file in (lead, noted):
                file.unlink(missing_ok=True)
            p=subprocess.Popen([sys.executable, BASE/"kurama.py", *args], cwd=self.app, text=True, env=self.env,
                               **{"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, **streams})
            self.addCleanup(lambda: (p.kill(), p.communicate()))
            wait(lead)
            return p, int(lead.read_text())
        def ended(p, pid):
            _, said=p.communicate(timeout=10)
            with self.assertRaises(ProcessLookupError, msg="The lead lives on"):
                os.kill(pid, 0)
            self.assertEqual(p.returncode, 130, said)
            self.assertIn("Interrupted call", self.cli("resume", run, code=2))
            return said
        args, stopped=("implement", run), 0
        for kind, sent in (("calm", [INT]), ("calm", [TERM]), ("calm", [HUP, HUP]),
                           ("stubborn", [HUP, HUP]), ("stubborn", [HUP, INT]), ("stubborn", [INT, TERM])):
            with self.subTest(kind=kind, sent=sent):
                self.env["HANG"]=kind
                p, pid=begin(*args)
                args=("resume", run, "--retry")
                stopped+=1
                p.send_signal(sent[0])
                if kind == "stubborn":  # Kurama has asked the lead to end and gives it three seconds
                    wait(noted)
                for number in sent[1:]:
                    p.send_signal(number)
                self.assertIn("Interrupted. Check status", ended(p, pid))
                self.assertEqual(self.events().count("work"), stopped)
        # The terminal is really gone, and with it the place for the last words.
        self.env["HANG"]="calm"
        ours, theirs=os.openpty()
        p, pid=begin(*args, stdout=theirs, stderr=theirs)
        os.close(theirs)
        os.close(ours)
        p.send_signal(HUP)
        ended(p, pid)
        # As under `nohup`: a closed terminal ends nothing.
        signal.signal(HUP, signal.SIG_IGN)
        p, _=begin(*args)
        p.send_signal(HUP)
        time.sleep(.2)
        (self.tmp/"go").touch()
        out, said=p.communicate(timeout=40)
        self.assertEqual([p.returncode, json.loads(out)["phase"]], [0, "done"], said)
        self.assertEqual([call["status"] for call in self.cli("budget", run)["attempts"] if call["role"] == "niten.work"],
                         ["interrupted"]*(stopped+1)+["recorded"])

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

    def test_unchanged_repair(self):
        """Kagami rejected the result and the repair wrote the same bytes. No review is reserved and Kagami is not
        asked again, with or without --retry. A retry runs the repair again."""
        run=self.ready()
        (self.tmp/"verdict").write_text("IMPLEMENTATION_DEFECT")
        self.env["SAME"]="1"
        first=["shinobi", "shogun", "review-plan", "work", "review-1", "review-final", "blind", "inspect", "work"]
        for flags, events, calls in (([], first, 9), ([], first, 9), (["--retry"], first+["work"], 10)):
            row=self.cli("resume", run, *flags, code=2)
            self.assertEqual([row["phase"], row["verdict"], row["repairs"], row["reserved_calls"]],
                             ["needs_input", "IMPLEMENTATION_DEFECT", 1, calls])
            self.assertIn("no changed implementation", row["reason"])
            self.assertEqual(self.events(), events)
        del self.env["SAME"]
        out=self.cli("resume", run, "--retry")
        self.assertEqual([out["phase"], out["verdict"], out["repairs"], out["reserved_calls"]], ["done", "PASS", 1, 14])
        self.assertEqual(self.events()[10:], ["work", "review-final", "blind", "inspect"])

    def test_restored_repair(self):
        """A repair changes the file, Niten asks for a revision, and the next repair restores the bytes that Kagami
        rejected. Niten approves them in a new final review. Kagami is still not asked again."""
        run=self.ready("--max-calls", "11")
        (self.tmp/"verdict").write_text("IMPLEMENTATION_DEFECT")
        self.env["SAME"]="1"
        self.assertEqual(self.cli("resume", run, code=2)["reserved_calls"], 9)
        del self.env["SAME"]
        self.env["DECISION"]="revise"
        self.assertIn("budget", self.cli("resume", run, "--retry", code=2))  # before the repair after the revision
        del self.env["DECISION"]
        self.env["SAME"]="1"
        row=self.cli("resume", run, "--extend", "4", code=2)
        self.assertEqual([row["phase"], row["verdict"], row["reserved_calls"]],
                         ["needs_input", "IMPLEMENTATION_DEFECT", 13])
        self.assertIn("no changed implementation", row["reason"])
        self.assertEqual(self.events()[9:], ["work", "review-final", "work", "review-final"])
        self.assertEqual(self.events().count("inspect"), 1)

    def test_limit_of_the_cases(self):
        """A plan with one stage reaches an accepted verdict after a revision of the plan or an implementation defect.
        After a plan defect or a research gap the run waits for a second approval, which the bench does not give."""
        for name in ("import", "staging"):
            case=json.loads((BASE/f"improve/cases/{name}.json").read_text())
            self.assertEqual([case["max_calls"], case["max_repairs"]], [12, 1])
        for repair, units in (("revise", 10), ("verdict", 12)):  # a revision of the plan, a repair after Kagami
            with self.subTest(repair):
                (self.app/"values.yaml").write_text("ready: false\n")
                (self.tmp/repair).write_text("IMPLEMENTATION_DEFECT")
                run=self.ready("--max-calls", str(case["max_calls"]), "--max-repairs", str(case["max_repairs"]))
                out=self.cli("implement", run)
                self.assertEqual([out[k] for k in ("phase", "verdict", "repairs", "reserved_calls")],
                                 ["done", "PASS", 1, units])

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
        self.assertEqual(json.loads((Path(research)/"run.json").read_text())["effort"], "high")
        self.assertEqual(self.cli("resume", row["id"])["phase"], "awaiting_approval")

    def test_research_only_recovery(self):
        """A research-only run keeps its scope. After an interrupted call and after a clarification it stops at the
        brief. `resume` from the brief plans, and from then on the run plans like any other."""
        self.env["BREAK_RESEARCH"]="1"
        self.cli("research", task="Enable readiness in staging", code=2)
        run=self.cli("list")[0]["id"]
        del self.env["BREAK_RESEARCH"]
        row=self.cli("resume", run, "--retry")
        self.assertEqual([row["phase"], self.events()], ["researched", ["shinobi"]*2])
        row=self.cli("clarify", run, task="Only the staging file.")
        self.assertEqual([row["phase"], self.events()], ["researched", ["shinobi"]*3])
        self.assertEqual(self.cli("resume", run)["phase"], "awaiting_approval")
        self.assertEqual(self.events()[3:], ["shogun", "review-plan"])
        row=self.cli("clarify", run, task="Keep production as it is.")
        self.assertEqual([row["phase"], self.events()[5:]], ["awaiting_approval", ["shinobi", "shogun", "review-plan"]])

    def test_research_only_late_creator(self):
        """A run has its ID before its first command holds the lock. A clarification that gets in between seals the
        brief. The command that made the run then meets a brief that it did not seal, and only `resume` plans."""
        @contextlib.contextmanager
        def late(repos):
            run=self.cli("list")[0]["id"]
            self.assertEqual(self.cli("clarify", run, task="Only the staging file.")["phase"], "researched")
            with locked(repos):
                yield
        out, here, mask=io.StringIO(), os.getcwd(), os.umask(0o077)
        os.chdir(self.app)
        try:
            with patch.dict(os.environ, self.env, clear=True), patch("hakke.cli.locked", late), \
                    patch("sys.stdin", io.StringIO("Enable readiness in staging")), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["research"]), 0)
        finally:
            os.chdir(here)
            os.umask(mask)
        row=json.loads(out.getvalue())
        state=json.loads((Path(row["run_dir"])/"state.json").read_text())
        self.assertEqual([row["phase"], self.events(), state["handoffs"], state["research_only"]],
                         ["researched", ["shinobi"], [], True])
        self.assertEqual(self.cli("resume", row["id"])["phase"], "awaiting_approval")
        self.assertEqual(self.events()[1:], ["shogun", "review-plan"])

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

    def refuse(self, name="notes.py", text='password = "exampleDummy0000"\n'):
        """Track a file that Shinobi's `read` refuses, and have the researcher cite its first line."""
        (self.app/name).write_text(text)
        for args in (["add", name], ["-c", "user.name=Local", "-c", "user.email=test@example.org", "commit",
                                     "-qm", name]):
            subprocess.run(["git", "-C", self.app, *args], check=True, env=self.env)
        self.env["CITE"]=name

    def corrected(self, rule):
        # The standalone skill meets this refusal in its session. Here Hakke researches once more by itself and
        # the researcher cites something else: no pause, no command of the user, one unit and one repair.
        out=self.cli("run", "--local", task="Enable readiness")
        self.assertIn("Researching once more", self.err)
        self.assertEqual([out["phase"], out["repairs"], out["reserved_calls"]], ["awaiting_approval", 1, 4])
        events=self.events()
        self.assertEqual([events[:2], events[3:]], [["shinobi", "shinobi"], ["shogun", "review-plan"]])
        self.assertRegex(events[2], "^rejection: Evidence rejected. .*"+rule)
        retro=self.cli("retro", out["id"])
        self.assertEqual([retro["counts"][k] for k in ("corrections", "retries", "pauses")], [1, 0, 0])
        self.assertIn("corrections 1", self.cli("retro", out["id"], "--text"))
        cited, asked, runs=self.cited(out["id"])
        self.assertEqual([cited, len(runs)], [{"values.yaml:1"}, 2])  # the refused brief and the sealed one

    def test_refused_credential_file(self):
        self.refuse()
        self.corrected("notes.py holds a possible credential")

    def test_refused_private_path(self):
        self.refuse("secrets.txt", "nothing private\n")
        self.corrected("secrets.txt matches a private path rule")

    def test_refused_then_existing_option(self):
        self.refuse()
        self.env["REUSE"]="1"
        # The corrected brief names an option that needs no change: the run stops there, as after one call.
        out=self.cli("run", "--local", task="Is readiness configurable?")
        self.assertEqual([out["phase"], out["can_stop"], out["plan"], self.events()[:2]],
                         ["researched", True, None, ["shinobi", "shinobi"]])
        self.assertEqual([[row["no_change"], row["current"]] for row in out["existing"]], [[True, True]])
        self.assertEqual(self.cli("stop", out["id"])["phase"], "stopped")
        retro=self.cli("retro", out["id"])
        self.assertEqual([retro["outcome"], retro["accepted"], retro["units"]]
                         + [retro["counts"][k] for k in ("corrections", "stops", "pauses")],
                         ["stopped", False, 2, 1, 1, 0])

    def test_refused_twice(self):
        self.refuse()
        self.env["STUBBORN"]="1"
        # The second brief cites the file again. The run waits, and the operator's retry buys no automatic call.
        row=self.cli("run", "--local", task="Enable readiness", code=2)
        self.assertEqual([row["phase"], row["repairs"], row["reserved_calls"]], ["needs_input", 1, 2])
        self.assertIn("possible credential", row["reason"])
        row=self.cli("resume", row["id"], "--retry", code=2)
        self.assertEqual([row["phase"], row["repairs"], row["reserved_calls"]], ["needs_input", 1, 3])
        counts=self.cli("retro", row["id"])["counts"]
        self.assertEqual([counts[k] for k in ("corrections", "retries", "pauses")], [1, 1, 2])
        del self.env["STUBBORN"]
        self.assertEqual(self.cli("resume", row["id"], "--retry")["phase"], "awaiting_approval")
        self.assertEqual(self.events().count("shinobi"), 4)
        # A brief was sealed, so the next research has its own correction: two calls, then it waits again.
        self.env["STUBBORN"]="1"
        row=self.cli("clarify", row["id"], task="Staging only.", code=2)
        self.assertEqual([row["phase"], row["repairs"], self.events().count("shinobi")], ["needs_input", 1, 6])

    def test_refused_within_limits(self):
        # Another rejection waits as before: a file that Git does not track.
        (self.app/"loose.py").write_text("x = 1\n")
        self.env["CITE"]="loose.py"
        row=self.cli("run", "--local", task="Enable readiness", code=2)
        self.assertEqual([row["phase"], row["repairs"], row["reserved_calls"]], ["needs_input", 0, 1])
        self.assertIn("not a tracked file", row["reason"])
        # No automatic call beyond the call budget, and none when the user allows no automatic repair.
        self.refuse()
        for limit in (["--max-calls", "1"], ["--max-repairs", "0"]):
            row=self.cli("run", "--local", *limit, task="Enable readiness", code=2)
            self.assertEqual([row["phase"], row["repairs"], row["reserved_calls"]], ["needs_input", 0, 1])
            self.assertIn("possible credential", row["reason"])
        self.assertEqual(self.events(), ["shinobi"]*3)
        self.assertEqual(self.cli("retro", row["id"])["counts"]["corrections"], 0)
        # The user's own retry is still there.
        self.assertEqual(self.cli("resume", row["id"], "--retry")["phase"], "awaiting_approval")

    def test_refused_then_interrupted(self):
        self.refuse()
        self.env.update(STUBBORN="1", BREAK_CORRECTION="1")
        # The automatic call dies without a receipt. Acknowledging it gives no second automatic call.
        self.assertIn("exited 4", self.cli("run", "--local", task="Enable readiness", code=2))
        run=self.cli("list")[0]["id"]
        self.assertIn("Interrupted", self.cli("resume", run, code=2))
        del self.env["BREAK_CORRECTION"]
        row=self.cli("resume", run, "--retry", code=2)
        self.assertEqual([row["phase"], row["repairs"], row["reserved_calls"]], ["needs_input", 1, 3])
        self.assertEqual(self.events().count("shinobi"), 3)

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

    def test_rejected_final_review(self):
        """Niten applies nothing of a reply that resolves a finding which is not open, and says so. The
        operator's retry repeats that review and nothing else, inside the budget."""
        run=self.ready("--max-calls", "6")
        (self.tmp/"resolve").write_text("STOCK-01")
        said=self.cli("implement", run, code=2)
        self.assertIn("exited 2. niten: ", said)  # the helper's message arrived whole
        self.assertIn("STOCK-01", said)
        self.assertEqual([self.cli("status", run)[k] for k in ("phase", "stage", "reserved_calls")],
                         ["code_review", "final", 6])
        self.assertIn("Interrupted", self.cli("resume", run, code=2))
        self.assertIn("budget", self.cli("resume", run, "--retry", code=2))
        self.assertEqual(self.events().count("review-final"), 1)
        self.assertIn("budget", self.cli("resume", run, "--extend", "1", code=2))
        self.assertEqual(self.events().count("review-final"), 2)
        self.assertNotIn("blind", self.events())
        row=self.cli("resume", run, "--extend", "2")
        self.assertEqual([row["phase"], row["verdict"], row["reserved_calls"]], ["done", "PASS", 9])
        self.assertEqual([self.events().count(name) for name in ("work", "review-1", "review-final", "blind", "inspect")],
                         [1, 1, 2, 1, 1])
        self.assertEqual([call["status"] for call in self.cli("budget", run)["attempts"]
                          if call["role"] == "niten.review.final"], ["interrupted", "recorded"])
        self.assertEqual(self.cli("retro", run)["counts"]["retries"], 1)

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

    def test_judged_tree(self):
        # The live runner asks Niten which tree stands there and compares it with the one that Kagami judged.
        sys.path.insert(0, str(BASE/"improve"))
        self.addCleanup(sys.path.remove, str(BASE/"improve"))
        import replay
        import score
        run=self.ready()
        folder=Path(self.cli("implement", run)["run_dir"])
        def files():
            # Niten writes its `.gitignore` again and opens its lock.
            return {str(path):path.read_bytes() for root in (self.app, folder) for path in root.rglob("*")
                    if path.is_file() and path.name not in (".gitignore", ".lock")}
        def result():
            state, before=json.loads((folder/"state.json").read_text()), files()
            facts=replay.identity(state, Path(FAMILY).resolve(), self.env)
            after=files()
            self.assertEqual([path for path in before if before[path] != after.get(path)], [])
            # A tree that Niten has not seen yet goes to its own object store. Nothing else is new.
            self.assertEqual([path for path in after if path not in before and "/objects-0/" not in path], [])
            return dict(job="staging", phase=state["phase"], verdict=state["verdict"], binding=facts)
        told=lambda row: (score.binding(row), score.judgment(row))
        accepted=result()
        self.assertEqual(told(accepted), ("bound", "accepted"))
        (self.tmp/"verdict").write_text("IMPLEMENTATION_DEFECT")
        self.cli("verify", run, code=1)
        self.assertEqual(told(result()), ("bound", "rejected"))
        (self.app/"values.yaml").write_text("ready: changed\n")  # after the judgment
        self.assertEqual(told(result()), ("unbound", "none"))
        (folder/"state.json").write_text(json.dumps(dict(json.loads((folder/"state.json").read_text()), plan=None)))
        lost=result()
        self.assertEqual([told(lost), list(lost["binding"]["niten"])], [("unknown", "none"), ["error"]])

    def test_stale_worktree(self):
        run=self.ready()
        self.cli("resume", run)
        (self.app/"values.yaml").write_text("ready: changed\n")
        self.assertIn("no longer reports complete", self.cli("verify", run, code=2))
        self.assertEqual(self.events().count("blind"), 1)
        self.assertNotEqual(self.cli("status", run)["phase"], "done")
