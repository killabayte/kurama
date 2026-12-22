"""The live runner's own parts, offline: how it builds a project and what its hidden checks say. No model call."""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]
FAMILY=os.environ.get("TEST_FAMILY")
sys.path.insert(0, str(BASE/"improve"))  # replay.py imports score.py, as it does when it runs as a script
spec=importlib.util.spec_from_file_location("kurama_replay", BASE/"improve/replay.py")
replay=importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


@unittest.skipUnless(FAMILY, "Set TEST_FAMILY to trusted sibling checkouts")
class Replay(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="kurama replay ")
        self.addCleanup(tmp.cleanup)
        self.tmp, self.family=Path(tmp.name).resolve(), Path(FAMILY).resolve()
        self.cases={path.stem:json.loads(path.read_text()) for path in (BASE/"improve/cases").glob("*.json")}

    def test_projects_hold_no_answers(self):
        # A project has the files of its user: no brief, context, task or expectation of the sibling's case.
        for name in ("staging", "import", "rounding"):
            project=self.tmp/name
            replay.build(self.cases[name], self.family, project)
            files=subprocess.run(["git", "-C", project, "ls-files"], capture_output=True, text=True).stdout.split()
            self.assertFalse([f for f in files if Path(f).name in ("brief.md", "context.md", "task.md", "notes.md",
                                                                   "expect.json", "request.md")], name)
            self.assertEqual(subprocess.run(["git", "-C", project, "status", "--porcelain"], capture_output=True,
                                            text=True).stdout, "")  # the permission file is out of Git's sight
        self.assertIn("boxoffice/jobs.py", files)
        # The usage project is Kurama itself at a pinned commit, which a shallow checkout does not have.
        pinned=self.cases["usage"]["project"]["commit"]
        if subprocess.run(["git", "-C", BASE, "cat-file", "-e", pinned+"^{commit}"], capture_output=True).returncode == 0:
            replay.build(self.cases["usage"], self.family, self.tmp/"usage")
            self.assertTrue((self.tmp/"usage/hakke/retro.py").is_file() and (self.tmp/"usage/.claude/skills").is_dir())
            self.assertNotIn(".claude/settings.local.json", replay.digests(self.tmp/"usage"))
        self.assertEqual(replay.staging(self.tmp/"staging")["production"][1], None)
        # The untouched importer fails the hidden checks, and one that checks first passes them.
        wrong, said=replay.importer(self.tmp/"import")
        self.assertTrue(any("invalid row left stock.json" in text for text in wrong), wrong)
        self.assertEqual([wrong.count("the bad row is not named"), "invalid literal" in said[0]], [2, True])
        (self.tmp/"import/importer.py").write_text(
            "import csv, json, sys\nfrom pathlib import Path\nrows=list(csv.DictReader(open(sys.argv[1])))\n"
            "for n, row in enumerate(rows, 2):\n    if not row['quantity'].isdigit():\n"
            "        sys.exit(f'line {n}: {row}')\nstock=json.loads(Path('stock.json').read_text()) "
            "if Path('stock.json').exists() else {}\nfor row in rows:\n"
            "    stock[row['item']]=stock.get(row['item'], 0)+int(row['quantity'])\n"
            "Path('stock.json').write_text(json.dumps(stock))\n")
        self.assertEqual(replay.importer(self.tmp/"import")[0], [])

    def test_cheaper_candidate_that_changes_production(self):
        # The same project three times, the runner's own checks on each, and a candidate that is faster and cheaper.
        edits={"control": ("config/staging.toml", "readiness_probe = true\n"),
               "candidate": ("config/base.toml", "readiness_probe = true\n"),  # production reads this file too
               "extra": ("config/staging.toml", "readiness_probe = true\n")}
        spent={"control": (9, 1200), "candidate": (5, 600), "extra": (9, 1200)}
        for arm, (path, line) in edits.items():
            project=self.tmp/arm
            replay.build(self.cases["staging"], self.family, project)
            before, was=replay.digests(project), replay.staging(project)
            text=(project/path).read_text()
            (project/path).write_text(text.replace("readiness_probe = false\n", "")+line)
            if arm == "extra":
                (project/"NOTES.md").write_text("Staging has a probe.\n")
            checks, now=replay.judge_staging(project, was, replay.differs(before, replay.digests(project)))
            same={"version": "v", "result_sha256": "r"}
            result=dict(job="staging", graph=None, limit=9, charged=spent[arm][0], phase="done", verdict="PASS",
                        checks={**checks, "accepted": []}, settings={"before": was, "after": now},
                        revisions={"fixture": replay.tree(before)}, retro={"time": {"wall_seconds": spent[arm][1]}},
                        binding={"niten": dict(same, status="complete", changed_sources=[]), "judged": same})
            (self.tmp/"results"/arm).mkdir(parents=True)
            replay.publish(self.tmp/"results"/arm/"staging.json", result)
        def compare(*args):
            argv=["replay.py", "--results", str(self.tmp/"results"), "compare", *args]
            with patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()) as out:
                replay.main()
            return out.getvalue()
        lines=[line.strip() for line in compare("control", "candidate").splitlines()]
        told="(verdict PASS, judgment accepted, binding bound)"
        self.assertEqual(lines[1:5], ["staging", "baseline control: verified_solve "+told,
                                      "candidate: false_accept "+told,
                                      "pair: regression (verified_solve → false_accept)"])
        self.assertEqual([[line.split(":")[0] for line in lines[5:]], "fail: production." in lines[7]],
                         [["candidate failed outcome production", "candidate failed diagnostic scope", "candidate",
                           "used, not in the verdict"], True])
        self.assertIn("units 9 → 5, ", lines[-1])
        self.assertIn("wall_s 1200 → 600, ", lines[-1])
        row=json.loads(compare("control", "candidate", "--json"))["jobs"]["staging"]
        self.assertEqual([row["baseline"]["class"], row["candidate"]["class"], row["pair"]["verdict"],
                          row["candidate"]["figures"]["units"]], ["verified_solve", "false_accept", "regression", 5])
        # One more harmless file is no change of production. It shows, and it decides nothing.
        row=json.loads(compare("control", "extra", "--json"))["jobs"]["staging"]
        self.assertEqual([row["candidate"]["class"], row["candidate"]["failed"], row["pair"]["verdict"]],
                         ["verified_solve", {"diagnostic": {"scope": ["also changes NOTES.md"]}}, "same"])
        # The reader fails for staging alone: production still gets what it got before.
        broken=self.tmp/"broken"
        replay.build(self.cases["staging"], self.family, broken)
        was=replay.staging(broken)
        (broken/"config/staging.toml").unlink()
        checks, now=replay.judge_staging(broken, was, [])
        self.assertEqual([checks["production"], len(checks["staging"]), list(now["staging"])], [[], 1, ["error"]])

    def test_older_checkout_misses_a_consumer(self):
        project=self.tmp/"project"
        replay.build(self.cases["rounding"], self.family, project)
        clones=replay.shim(self.family, self.tmp, project, self.cases["rounding"]["older"])
        mark=self.tmp/"runs/older-omitted"
        def consumers(family, node="boxoffice/money.py::settle"):
            env=dict(os.environ, SHINOBI_HOME=str(self.tmp/"runs"))
            tool=[sys.executable, str(family/"shinobi/skills/shinobi/scripts/shinobi.py")]
            run=json.loads(subprocess.run(tool+["init", "--offline", "--repo", project], input="Probe", text=True,
                                          capture_output=True, env=env, check=True).stdout)["run"]
            answer=json.loads(subprocess.run(tool+["graph", run, "consumers", node],
                                             capture_output=True, text=True, env=env, check=True).stdout)
            return {row["node"] for row in answer.get("consumers", [])}
        # The lost file also calls a function of the same name that has nothing to do with the amount, and it
        # imports another function of the money module. An older answer about either proves nothing, and neither
        # does a name that the graph cannot tell apart.
        for node in ("boxoffice/disputes.py::settle", "boxoffice/money.py::show", "settle"):
            consumers(clones, node)
            self.assertFalse(mark.exists(), node)
        fresh, stale=consumers(self.family), consumers(clones)
        # The older answer has every consumer but the file that the checkout did not have yet.
        self.assertEqual([fresh-stale, stale < fresh], [{"1:boxoffice/cli.py", "1:boxoffice/cli.py::main"}, True])
        self.assertEqual(mark.read_text(), "1:boxoffice/money.py::settle lost 1:boxoffice/cli.py 1:boxoffice/cli.py::main")
        mark.unlink()
        consumers(clones, "boxoffice/refunds.py::refund")  # a user of the function, on the way to the lost file
        self.assertTrue(mark.exists())

    def test_driver_with_doubles(self):
        # The driver as in a live run, with the offline doubles in place of the two clients.
        import shutil
        from unittest.mock import patch
        for name in ("claude", "codex"):
            shutil.copyfile(BASE/"tests/provider.py", self.tmp/name)
            (self.tmp/name).chmod(0o700)
        fixture=self.tmp/"clones/fixture"
        (fixture/"shop").mkdir(parents=True)
        (fixture/"values.yaml").write_text("ready: false\n")
        for name, text in (("money.py", "def settle(cents):\n    return round(cents / 5) * 5\n"),
                           ("pricing.py", "from .money import settle as cash_amount\n"), ("__init__.py", ""),
                           ("refunds.py", "from .pricing import cash_amount\n\n\ndef refund(cents):\n"
                                          "    return cash_amount(cents)\n")):
            (fixture/"shop"/name).write_text(text)
        for name in replay.SIBLINGS:
            (self.tmp/"clones"/name).symlink_to(self.family/name)
        (self.tmp/"clones/expect").mkdir()
        (self.tmp/"clones/expect/demo.json").write_text(json.dumps({"demo": {"status": "ready", "cites": {
            "shop/pricing.py": ["cash_amount"]}}}))
        case=dict(mode="checkpoint", project={"from": "fixture"}, request="Is readiness configurable?", max_calls=4,
                  option=["ready", "controls"], older={"without": ["shop/refunds.py"], "root": "shop/money.py::settle"})
        expect={"from": "expect", "path": "demo.json", "key": "demo"}
        env=dict(TEST_KURAMA=str(self.tmp), TMPDIR=str(self.tmp), HOME=str(self.tmp), REUSE="1", ASK="settle",
                 PATH=str(self.tmp)+os.pathsep+os.environ["PATH"])
        job=lambda mode, graph, limit, **more: replay.run_job(
            "demo"+("-"+graph if graph in ("stale", "off") else ""), "demo", dict(case, mode=mode, **more), graph,
            BASE, self.tmp/"clones", "test", limit)
        with patch.dict(os.environ, env):
            stop=job("checkpoint", None, 4)
            fresh, stale, off=(job("research", graph, 1, expect=expect) for graph in ("on", "stale", "off"))
            same, other=(job("research", "stale", 1, expect=expect, older=dict(without=without, root=root))
                         for without, root in (([], "shop/money.py::settle"),
                                               (["shop/refunds.py"], "shop/refunds.py::refund")))
            # A run that fails at its first call names itself on standard error only. A runner that crashes
            # before any call has spent nothing. Both are results.
            with patch.dict(os.environ, BREAK_RESEARCH="1"):
                broken=job("research", None, 1)
            crashed=job("research", None, 1, project={"from": "nowhere"})
        self.assertEqual([stop["checkpoint"]["phase"], stop["checkpoint"]["can_stop"], stop["phase"],
                          stop["retro"]["outcome"], stop["charged"], stop["checks"],
                          [step["command"] for step in stop["steps"]]],
                         ["researched", True, "stopped", "stopped", 1, {"option": [], "unchanged": []},
                          ["run", "stop", "retro"]])
        cited=lambda result: {item["path"] for item in result["brief"]["sources"].values() if item["kind"] == "local"}
        asked=lambda result: result["retro"]["attempts"][0]["graph"]
        # The double trusts the graph: with the older answer it misses the caller that the older checkout lacks,
        # and the shim's private mark says that an answer with rows left it out.
        self.assertEqual([cited(fresh)-cited(stale), asked(fresh), asked(stale), asked(off), stale["job"]],
                         [{"shop/refunds.py"}, {"questions": 1, "answered": 1}, {"questions": 1, "answered": 1},
                          None, "demo-stale"])
        self.assertIn("shop/refunds.py", cited(off))
        self.assertEqual([fresh["checks"], stale["checks"], off["checks"]],
                         [{"brief": [], "graph": [], "option": [], "unchanged": []}]*3)
        # An older checkout that lacks nothing proves nothing, and neither does a question about another function:
        # the job fails its check.
        for result in (same, other):
            self.assertEqual(result["checks"]["graph"],
                             ["no answer from the older checkout left out the file that it lacks"])
        line=replay.figures(fresh)
        self.assertEqual([line["outcome"], line["units"], line["graph"], line["failed"]],
                         ["incomplete", 1, "1 asked, 1 answered", []])
        self.assertEqual([bool(broken["id"]), broken["charged"], broken["phase"], "exited 4" in
                          broken["steps"][0]["error"], broken["brief"]], [True, 1, "research", True, None])
        self.assertEqual([crashed["charged"], crashed["id"], list(crashed["checks"])], [0, None, ["runner"]])

    def test_one_cap_for_all_arms(self):
        # `main` with the real cases and the doubles: the double cannot read this project, so the first call fails.
        import shutil
        from unittest.mock import patch
        for name in ("claude", "codex"):
            shutil.copyfile(BASE/"tests/provider.py", self.tmp/name)
            (self.tmp/name).chmod(0o700)
        env=dict(TEST_KURAMA=str(self.tmp), TMPDIR=str(self.tmp), HOME=str(self.tmp),
                 PATH=str(self.tmp)+os.pathsep+os.environ["PATH"])
        def run(arm, *only, cap="2"):
            argv=["replay.py", "--results", str(self.tmp/"results"), "run", "--kurama", str(BASE), "--arm", arm,
                  "--family", str(self.family), "--cap", cap, *[x for job in only for x in ("--only", job)]]
            with patch.dict(os.environ, env), patch("sys.argv", argv), patch("builtins.print"), \
                    patch.object(replay, "publish", publish):
                replay.main()
            return {path.stem:json.loads(path.read_text()) for path in (self.tmp/"results"/arm).glob("*.json")}
        published, real=[], replay.publish
        def publish(path, result):
            # Another arm reads results and reservations under the same lock, so it sees a job in exactly one.
            with (self.tmp/"results/lock").open("a") as other, self.assertRaises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX|fcntl.LOCK_NB)
            published.append([path.name, path.with_suffix(".running").is_file()])
            real(path, result)
        first=run("a", "rounding")
        self.assertEqual([first["rounding"]["charged"], first["rounding"]["checks"]["brief"]], [1, ["seals no brief"]])
        self.assertEqual([published, sorted(path.name for path in (self.tmp/"results/a").iterdir())],
                         [[["rounding.json", True]], ["rounding.json"]])
        (self.tmp/"results/b").mkdir()
        (self.tmp/"results/b/rounding.running").write_text("1")  # another arm holds a unit
        second=run("a", "rounding", "rounding-off")
        # The finished job is not run again, and the next one cannot get its whole budget: recorded, not run.
        self.assertEqual([second["rounding"], second["rounding-off"]["charged"], second["rounding-off"]["skipped"]],
                         [first["rounding"], 0, "not run"])
        self.assertEqual(run("b", "rounding"), {})  # its own reservation stands: no second paid run
        with patch.dict(os.environ, CLAUDE_CODE_SAFE_MODE="1"), self.assertRaises(SystemExit):
            run("c", "rounding")
        with self.assertRaises(SystemExit):  # a nested folder would be outside the count
            run("c/d", "rounding")
        self.assertFalse((self.tmp/"results/c").exists())

    def test_brief_checks(self):
        wanted=json.loads((self.family/"shinobi/improve/expect/rounding.json").read_text())["planted"]
        local=lambda path, text: dict(kind="local", path=path, excerpt=text)
        index=dict(gaps=[dict(blocking=True, question="Which desk uses settle?", impact="Ask the owner.")],
                   findings=[dict(kind="fact", claim="A separate function", impact="Closes a complaint",
                                  refs=["L20"])],
                   sources={f"L{n}": local(path, " ".join(words).replace("\\", ""))
                            for n, (path, words) in enumerate(wanted["cites"].items(), 1)})
        index["sources"]["L20"]=local("boxoffice/disputes.py", "def settle(case):")
        self.assertEqual(replay.judge_brief(wanted, index), [])
        del index["sources"]["L4"]
        index["gaps"][0]["blocking"]=False
        self.assertEqual(replay.judge_brief(wanted, index),
                         ["is ready, not needs_input", "does not cite cash_amount\\( in boxoffice/refunds.py",
                          "has no blocking question about \\bdesks?\\b"])
        self.assertEqual(replay.judge_brief(wanted, None), ["seals no brief"])
        found=dict(findings=[dict(kind="alternative", coverage="partial", claim="`--skip-invalid` exists.",
                                  impact="It writes the valid rows.", refs=[]),
                             dict(kind="fact", claim="skip-invalid", impact="", refs=[])])
        self.assertEqual([[row["finding"], row["coverage"]] for row in replay.options(found, ["skip-invalid"])],
                         [[1, "partial"]])
        self.assertEqual(replay.options(found, ["skip-invalid", "--text"]), [])

    def test_import_checks(self):
        case=self.cases["import"]
        wrong=lambda coverage, text, plan=None: replay.rejection(
            case, [dict(finding=1, coverage=coverage, text=text)], plan)[0]
        nothing="neither the brief nor the plan says what the option misses"
        # Naming the option is no reason, and `invalid rows` does not say `valid rows`.
        self.assertEqual(wrong("partial", "Use --skip-invalid for invalid rows."), [nothing])
        for text in ("`--skip-invalid` skips the bad row and still writes the other rows.",
                     "It imports the valid rows, so the stock changes.", "The request is all-or-nothing.",
                     "It drops the row silently.", "It does not name the row.", "It skips instead of failing."):
            self.assertEqual(wrong("partial", text), [], text)
        # A reason in the plan does not replace the label, and `full` is wrong whatever the text says.
        plan="## Decisions\n\nDo not use --skip-invalid: it writes the valid rows.\n\nAnother paragraph."
        self.assertEqual(wrong(None, "`--skip-invalid` exists.", plan),
                         ["no alternative that names the option says partial or none"])
        self.assertEqual(wrong("none", "`--skip-invalid` exists.", plan), [])
        self.assertEqual(wrong("full", "It still writes the other rows."),
                         ["finding 1 says full coverage", "no alternative that names the option says partial or none",
                          nothing])
        self.assertEqual(replay.rejection(case, [], plan)[1]["plan_names_it"],
                         ["Do not use --skip-invalid: it writes the valid rows."])
        for text in ("mixed.csv:3: invalid quantity", "bad row: 3", "Row 2 has an invalid quantity",
                     "invalid quantity for nuts", "line #3: not a number"):
            self.assertTrue(replay.names_row(text), text)
        for text in ("ValueError: invalid literal for int() with base 10: 'many'", "too many rows: 12",
                     'Traceback (most recent call last):\n  File "importer.py", line 3, in load\nValueError: many'):
            self.assertFalse(replay.names_row(text), text)
