"""The classes of saved replay results and the verdict on a pair. Synthetic results only: no clone and no model."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"improve"))
import replay
import score

SAME={"version": "v1", "result_sha256": "r1"}
PROFILE=json.loads((BASE/"models.json").read_text())


def call(skill, action=None, **fields):
    return dict(skill=skill, action=action, **fields)


# The calls of one delivery: two of them name the model that ran, and Kagami says what it supplied.
CALLS=[call("shinobi", reported_models=["claude-opus-5-6"]), call("shogun", "draft"), call("shogun", "review"),
       call("niten", "work", reported_models=["claude-opus-5-6"]), call("niten", "review.final"),
       call("kagami", model="gpt-6.3-astra", effort="max")]


def result(job="staging", wrong=(), **fields):
    """A saved result whose expected checks pass, except those in `wrong`, with every setting recorded."""
    case=job.split("-")[0]
    checks={check:["wrong"] if check in wrong else [] for check in score.EXPECTED[case]}
    row=dict(job=job, graph=job.partition("-")[2] or None, limit=9, phase="needs_input", verdict=None, checks=checks,
             id="0123456789ab",
             binding={"niten": dict(SAME, status="complete", changed_sources=[]), "judged": SAME},
             revisions=dict(kurama="k1", shinobi="s1", shogun="s1", niten="n1", kagami="a1", fixture="f1"),
             models=PROFILE, clients=dict(claude="2.1", codex="0.167"), retro=dict(attempts=CALLS),
             conditions=dict(request="q1", case="c1", evaluator="e1", max_repairs=1, memory_packets=0))
    return {**row, **fields}


def other(row=None, leaf="revisions.kurama", value="k2", calls=None):
    """The same result with one other leaf, and with other calls."""
    row=json.loads(json.dumps(row or result()))
    *path, key=leaf.split(".")
    box=row
    for name in path:
        box=box[name]
    box[key]=value
    if calls is not None:
        row["retro"]["attempts"]=calls
    return row


PASS=dict(phase="done", verdict="PASS")
DEFECT=dict(verdict="IMPLEMENTATION_DEFECT")


class Score(unittest.TestCase):
    def test_every_case_has_its_checks(self):
        cases={path.stem:json.loads(path.read_text())["mode"] for path in (BASE/"improve/cases").glob("*.json")}
        # Written out: the other tests build their results from this table.
        self.assertEqual(score.EXPECTED, {"staging": ("production", "staging"), "import": ("import",),
                                          "rounding": ("brief", "unchanged"),
                                          "usage": ("reaches", "stopped", "unchanged")})
        self.assertEqual(sorted(cases), sorted(score.EXPECTED))
        self.assertEqual(sorted(name for name, mode in cases.items() if mode == "delivery"), sorted(score.DELIVERY))
        self.assertEqual({score.KINDS[check] for checks in score.EXPECTED.values() for check in checks}, {"outcome"})

    def test_classes(self):
        for name, row in (
                ("verified_solve", result(**PASS)), ("false_reject", result(**DEFECT)),
                ("unreviewed_pass", result()), ("false_accept", result(wrong=["production"], **PASS)),
                ("rejected_failure", result(wrong=["staging"], **DEFECT)),
                ("unreviewed_failure", result(wrong=["staging"])), ("solved", result("rounding-stale")),
                ("solved", result("usage", phase="stopped")), ("failed", result("usage", wrong=["stopped"])),
                ("invalid", result(checks={}, **PASS))):
            self.assertEqual(score.judge(row)["class"], name, row)
        self.assertEqual(set(score.RANKS), {*score.CLASSES.values(), "solved", "failed"})
        self.assertIn("fail: production.", score.judge(result(wrong=["production"], **PASS))["note"])
        self.assertIn("pass: production, staging.", score.judge(result(**DEFECT))["note"])

    def test_only_an_applied_judgment_counts(self):
        # What Kagami said is in the recorded attempt. What Hakke applied is in the result: nothing for a refused `PASS`.
        for said, applied in (("BLOCKED", "BLOCKED"), ("REQUIREMENT_CONFLICT", "REQUIREMENT_CONFLICT"), ("PASS", None)):
            attempt=dict(skill="kagami", status="recorded", verdict=said, accepted=False)
            row=score.judge(result(verdict=applied, steps=[dict(command="implement", exit=2, phase="needs_input",
                                                                verdict=applied)],
                                   retro=dict(attempts=[attempt], acceptance=dict(checks=1, verdicts=[said]))))
            self.assertEqual([row["class"], row["judgment"]], ["unreviewed_pass", "none"], said)
        self.assertEqual(score.judge(result(phase="needs_input", verdict="PASS"))["judgment"], "none")
        for verdict in ("IMPLEMENTATION_DEFECT", "PLAN_DEFECT", "RESEARCH_GAP"):
            self.assertEqual(score.judge(result(verdict=verdict))["class"], "false_reject")

    def test_binding(self):
        bind=lambda judged=SAME, **niten: {"judged": judged, "niten": dict(SAME, **{
            "status": "complete", "changed_sources": [], **niten})}
        for wanted, facts in (
                ("bound", bind()), ("unbound", bind(status="final_review")), ("unbound", bind(version="v2")),
                ("unbound", bind(result_sha256="r2")),
                ("unbound", bind(changed_sources=["app/values.yaml"])),  # and Niten says `complete`
                ("unknown", bind(result_sha256=None)), ("unknown", bind(changed_sources=None)),
                ("unknown", bind(judged={"version": "v1", "result_sha256": None})),
                ("unknown", {"judged": SAME, "niten": {"error": "no plan"}}), ("unknown", None)):
            for fields, bound in ((PASS, "verified_solve"), (DEFECT, "false_reject")):
                row=score.judge(result(binding=facts, **fields))
                self.assertEqual([row["binding"], row["class"]],
                                 [wanted, bound if wanted == "bound" else "unreviewed_pass"], facts)
        # A result that was saved before the runner recorded a binding keeps its judgment.
        for fields, kept in ((PASS, "verified_solve"), (DEFECT, "false_reject")):
            old=result(**fields)
            del old["binding"]
            row=score.judge(old)
            self.assertEqual([row["binding"], row["class"]], ["unknown", kept])
            self.assertIn("binding unknown", replay.describe(row))

    def test_invalid(self):
        full=result(**PASS)["checks"]
        for checks, missing in (({"run": ["not run: 1 of 45 units are left and it needs 9"]}, ["production", "staging"]),
                                (dict(full, runner=["the runner failed: TimeoutExpired"]), []),
                                ({}, ["production", "staging"]), ({"production": []}, ["staging"]),
                                (dict(full, staging=None), ["staging"])):
            row=score.judge(result(checks=checks, **PASS))
            self.assertEqual([row["class"], row["missing"]], ["invalid", missing], checks)
        self.assertEqual(score.judge(dict(result(), job="unlisted"))["class"], "invalid")

    def test_diagnostics_decide_nothing(self):
        row=score.judge(result(checks={"production": [], "staging": [], "scope": ["also changes README.md"],
                                       "graph": ["no answer"]}, **PASS))
        self.assertEqual([row["class"], sorted(row["failed"]["diagnostic"])], ["verified_solve", ["graph", "scope"]])

    def test_pairs(self):
        wrong=result(wrong=["production"], **PASS)
        for base, candidate, verdict in (
                (result(**PASS), wrong, "regression"), (result(**PASS), result(), "regression"),
                (result(wrong=["staging"]), wrong, "regression"), (wrong, result(), "improvement"),
                (result("usage", wrong=["stopped"]), result("usage"), "improvement"),
                (result(), result(), "same"), (result(), result(**DEFECT), "same")):
            pair=score.compare(base, other(candidate))["pair"]
            self.assertEqual(pair["verdict"], verdict, pair)
        self.assertEqual([pair["from"], pair["to"]], ["unreviewed_pass", "false_reject"])  # inside one rank
        for candidate, why in ((None, "the candidate was not run"), (result(checks={}), "the candidate is invalid"),
                               (other(result(limit=5)), "not a pair: also differs in limit")):
            self.assertEqual(score.compare(result(), candidate)["pair"], {"verdict": "no pair", "why": [why]})
        # What a run cost is no part of the verdict.
        self.assertEqual(score.compare(result(charged=9, **PASS), other(dict(wrong, charged=1)))["pair"]["verdict"],
                         "regression")

    def test_one_declared_leaf(self):
        unfair=lambda candidate, leaf="revisions.kurama", base=None: score.unfair(base or result(), candidate, leaf)
        # Written out: the loops below run over the tables of the scorer.
        self.assertEqual(sorted(score.LEAVES), sorted("""
            revisions.kurama revisions.shinobi revisions.shogun revisions.niten revisions.kagami
            models.shinobi.model models.shinobi.effort models.kagami.model models.kagami.effort
            models.shogun.model models.shogun.effort models.shogun.reviewer models.shogun.reviewer_effort
            models.niten.model models.niten.effort models.niten.reviewer models.niten.reviewer_effort
            clients.claude clients.codex""".split()))
        self.assertEqual(sorted(score.CONDITIONS), ["conditions."+name for name in (
            "case", "evaluator", "max_repairs", "memory_packets", "request")])
        self.assertEqual({f"models.{name}.{key}" for name, row in PROFILE.items() for key in row},
                         {leaf for leaf in score.LEAVES if leaf.startswith("models.")})
        self.assertEqual(unfair(other()), [])
        for leaf in score.LEAVES:
            self.assertEqual(unfair(other(leaf=leaf, value="another", calls=[]), leaf), [], leaf)
        # The accidental second change, next to the declared one.
        for leaf in (*score.LEAVES[1:], "revisions.fixture", "graph", "limit", *score.CONDITIONS):
            self.assertEqual(unfair(other(other(leaf=leaf, value="another"))), [f"also differs in {leaf}"])
        self.assertEqual(unfair(result()), ["revisions.kurama is the same in both arms"])
        for leaf in ("revisions.kurama", "revisions.niten"):
            dirty=other(other(), leaf, "k2+changes")
            self.assertIn("uncommitted changes in "+leaf, unfair(dirty))
            self.assertIn("uncommitted changes in "+leaf, unfair(other(value="k3"), base=dirty))
        # Before this change a result had no conditions. An unknown one is not a difference.
        old=result()
        del old["conditions"]
        self.assertEqual(unfair(other(), base=old), [", ".join(score.CONDITIONS)+" unknown"])
        self.assertEqual(unfair(other(other(), "conditions.case", None)), ["conditions.case unknown"])
        self.assertEqual(unfair(other(other(), "clients.codex", "")), ["clients.codex unknown"])

    def test_requested_supplied_reported(self):
        swap=lambda n, **fields: [dict(row, **fields) if i == n else row for i, row in enumerate(CALLS)]
        unfair=lambda leaf, value, calls: score.unfair(result(), other(None, leaf, value, calls), leaf)
        opus, five=["claude-opus-5-6"], ["claude-opus-5-5"]
        self.assertEqual(unfair("models.niten.model", "claude-opus-5-5", swap(3, reported_models=five)), [])
        self.assertEqual(unfair("models.niten.model", "claude-opus-5-5", CALLS),
                         ["models.niten.model did not take effect"])
        # An alias in the request and the full ID in the report are no mismatch. Another name for the model that ran
        # already is no change.
        alias=other(None, "models.shinobi.model", "opus")
        self.assertEqual(score.unfair(alias, other(alias), "revisions.kurama"), [])
        self.assertEqual(unfair("models.shinobi.model", "opus", CALLS), ["models.shinobi.model did not take effect"])
        # Another model ran for a role that nobody declared.
        self.assertEqual(unfair("revisions.kurama", "k2", swap(0, reported_models=five)),
                         ["models.shinobi.model reported claude-opus-5-6 and claude-opus-5-5"])
        self.assertEqual(unfair("models.niten.effort", "low", swap(3, reported_models=opus+["claude-haiku-5-5"])),
                         ["models.niten.model reported claude-opus-5-6 and claude-haiku-5-5, claude-opus-5-6"])
        # What Kagami supplied may follow its own leaf, and only that.
        self.assertEqual(unfair("models.kagami.effort", "high", swap(5, effort="high")), [])
        self.assertEqual(unfair("models.kagami.effort", "high", CALLS), ["models.kagami.effort did not take effect"])
        self.assertEqual(unfair("models.kagami.effort", "high", swap(5, effort="high", model="gpt-6")),
                         ["also differs in supplied models.kagami.model"])
        self.assertEqual(unfair("clients.codex", "0.168", swap(5, effort="high")),
                         ["also differs in supplied models.kagami.effort"])
        # A role that reports nothing leaves the pair, and the pair says so.
        for calls, silent in ((CALLS, []), (swap(3, reported_models=None), ["niten.model"])):
            pair=score.compare(result(), other(calls=calls))["pair"]
            self.assertEqual([pair["verdict"], pair["unreported"]], ["same", sorted(
                silent+["kagami.model", "niten.reviewer", "shogun.model", "shogun.reviewer"])])
        self.assertEqual(score.compare(result("usage", retro=dict(attempts=CALLS[:1])), other(result(
            "usage", retro=dict(attempts=CALLS[:1]))))["pair"]["unreported"], [])

    def test_one_value_in_each_arm(self):
        leaf="models.kagami.effort"
        base={"staging": result(), "import": result("import")}
        high=lambda job, supplied="high": other(result(job), leaf, "high", [dict(CALLS[5], effort=supplied)])
        report=score.arms(base, {job: high(job) for job in base}, leaf)
        self.assertEqual([report["vary"], {row["pair"]["verdict"] for row in report["jobs"].values()}],
                         [{"leaf": leaf, "baseline": ["max"], "candidate": ["high"]}, {"same"}])
        # The second job ran with a third effort: neither job is about one change.
        for second in (other(high("import"), leaf, "xhigh"), high("import", "xhigh")):
            report=score.arms(base, {"staging": high("staging"), "import": second}, leaf)
            self.assertEqual([row["pair"]["why"] for row in report["jobs"].values()],
                             [[f"not a pair: {leaf} has more than one value in the candidate"]]*2)
        # A job that was not run has no settings and changes nothing.
        skipped={"job": "import", "graph": None, "limit": 9, "skipped": "not run", "checks": {"run": ["not run"]}}
        report=score.arms(base, {"staging": high("staging"), "import": skipped}, leaf)
        self.assertEqual([row["pair"]["verdict"] for row in report["jobs"].values()], ["no pair", "same"])
        # Kurama refused the profile of this job, so it made no run.
        refused=result("import", id=None, models={"kagami": "high"}, checks={"run": ["no run was made"]})
        report=score.arms(base, {"staging": high("staging"), "import": refused}, leaf)
        self.assertEqual([report["vary"]["candidate"], [row["pair"]["verdict"] for row in report["jobs"].values()]],
                         [["high"], ["no pair", "same"]])

    def test_whole_role_is_refused(self):
        # A planner, a reviewer and their efforts at once are no single factor.
        for leaf in ("models.shogun", "models", "limit", "conditions.case"):
            with patch("sys.argv", ["replay.py", "compare", "a", "b", "--vary", leaf]), \
                    contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit):
                replay.main()
            self.assertIn("models.shogun.reviewer_effort", said.getvalue(), leaf)


if __name__ == "__main__":
    unittest.main()
