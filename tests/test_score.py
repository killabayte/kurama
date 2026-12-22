"""The classes of saved replay results and the verdict on a pair. Synthetic results only: no clone and no model."""
import json
from pathlib import Path
import sys
import unittest

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"improve"))
import replay
import score

SAME={"version": "v1", "result_sha256": "r1"}


def result(job="staging", wrong=(), **fields):
    """A saved result whose expected checks pass, except those in `wrong`."""
    case=job.split("-")[0]
    checks={check:["wrong"] if check in wrong else [] for check in score.EXPECTED[case]}
    row=dict(job=job, graph=job.partition("-")[2] or None, limit=9, phase="needs_input", verdict=None, checks=checks,
             binding={"niten": dict(SAME, status="complete", changed_sources=[]), "judged": SAME})
    return {**row, **fields}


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
            pair=score.compare(base, candidate)["pair"]
            self.assertEqual(pair["verdict"], verdict, pair)
        self.assertEqual([pair["from"], pair["to"]], ["unreviewed_pass", "false_reject"])  # inside one rank
        for candidate, why in ((None, "the candidate was not run"), (result(checks={}), "the candidate is invalid"),
                               (result(limit=5, clients={"codex": "2"}), "different budgets, clients")):
            self.assertEqual(score.compare(result(), candidate)["pair"], {"verdict": "no pair", "why": [why]})
        # What a run cost is no part of the verdict.
        self.assertEqual(score.compare(result(charged=9, **PASS), dict(wrong, charged=1))["pair"]["verdict"],
                         "regression")


if __name__ == "__main__":
    unittest.main()
