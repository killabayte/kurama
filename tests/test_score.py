"""The classes of saved replay results and the verdict on a pair. Synthetic results only: no clone and no model."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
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


def told(calls, value, measured=None):
    """One counter as `retro` gives it: `value` for each call that reported it."""
    measured=calls if measured is None else measured
    return {"value": value*measured if measured else None, "measured": measured}


def used(usd=(1, 0, 1, 0), seconds=600, codex=(1, 2, 1), unread=0, calls=None, **fields):
    """The retrospective of a delivery with seven calls, in the shape of hakke/retro.py. Each call reports 100 tokens
    in and 10 out, and `usd` says how many calls of each skill report half a dollar."""
    tokens=lambda n, **more: dict(calls=n, input_tokens=told(n, 100), output_tokens=told(n, 10), **more)
    plans=dict(unread_plans=unread)
    skills=[dict(skill="shinobi", calls=1, claude=tokens(1)),
            dict(skill="shogun", calls=2, claude=tokens(1, **plans), codex=tokens(codex[0], **plans)),
            dict(skill="niten", calls=3, claude=tokens(1), codex=tokens(codex[1], **plans)),
            dict(skill="kagami", calls=1, codex=tokens(codex[2]))]
    for row, measured in zip(skills, usd):
        row["usd"]=told(row["calls"], 0.5, measured)
    return dict(attempts=calls or [*CALLS[:4], call("niten", "review.1"), *CALLS[4:]], skills=skills,
                time=dict(wall_seconds=seconds), outcome="accepted", **fields)


def studied(**fields):
    """The retrospective of a research job: one Claude call."""
    return dict(attempts=CALLS[:1], skills=used()["skills"][:1], time=dict(wall_seconds=60), outcome="needs_input",
                **fields)


def brought(option=True, brief=True, works=True, **fields):
    """A delivery of the case `import`: does the brief name the option that looks like the answer, does it say what the
    option misses, and does the importer work?"""
    checks={"option": [] if option else ["wrong"], "import": [] if works else ["wrong"],
            "rejected_with_reason": [] if brief else ["wrong"]}
    told={"brief": ["it writes the valid rows"] if brief else [], "plan": ["still fails, before any write"]}
    row=dict(checks=checks, options=[{"coverage": "partial"}] if option else [], rejection=told, plan="A plan")
    return result("import", **{**row, **fields})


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
            row=score.group({1: result()}, {1: other(calls=calls)}, "revisions.kurama")
            self.assertEqual([row["pair"]["verdict"], row["unreported"]], ["same", sorted(
                silent+["kagami.model", "niten.reviewer", "shogun.model", "shogun.reviewer"])])
        brief=result("usage", retro=dict(attempts=CALLS[:1]))
        self.assertEqual(score.group({1: brief}, {1: other(brief)}, "revisions.kurama")["unreported"], [])

    def test_one_value_in_each_arm(self):
        leaf="models.kagami.effort"
        base={"staging": {1: result()}, "import": {1: result("import")}}
        high=lambda job, supplied="high": {1: other(result(job), leaf, "high", [dict(CALLS[5], effort=supplied)])}
        report=score.arms(base, {job: high(job) for job in base}, leaf)
        self.assertEqual([report["vary"], {row["pair"]["verdict"] for row in report["jobs"].values()}],
                         [{"leaf": leaf, "baseline": ["max"], "candidate": ["high"]}, {"same"}])
        # The second job ran with a third effort: neither job is about one change.
        for second in ({1: other(high("import")[1], leaf, "xhigh")}, high("import", "xhigh")):
            report=score.arms(base, {"staging": high("staging"), "import": second}, leaf)
            self.assertEqual([row["pair"]["why"] for row in report["jobs"].values()],
                             [[f"not a pair: {leaf} has more than one value in the candidate"]]*2)
        # A job that was not run has no settings and changes nothing.
        skipped={"job": "import", "graph": None, "limit": 9, "skipped": "not run", "checks": {"run": ["not run"]}}
        report=score.arms(base, {"staging": high("staging"), "import": {1: skipped}}, leaf)
        self.assertEqual([row["pair"]["verdict"] for row in report["jobs"].values()], ["no pair", "same"])
        # Kurama refused the profile of this job, so it made no run.
        for models in ({"kagami": "high"}, {"kagami": {"effort": ["high"]}}, ["kagami"]):
            refused=result("import", id=None, models=models, checks={"run": ["no run was made"]})
            report=score.arms(base, {"staging": high("staging"), "import": {1: refused}}, leaf)
            self.assertEqual([report["vary"]["candidate"], [row["pair"]["verdict"] for row in report["jobs"].values()]],
                             [["high"], ["no pair", "same"]])

    def decision(self, base, candidate, leaf="revisions.kurama", value="k2", calls=None):
        """The decision on two arms, each the trials of its jobs. The candidate differs in the leaf."""
        number=lambda jobs, change: {job: {n: change(row) for n, row in enumerate(rows, 1) if row}
                                     for job, rows in jobs.items()}
        return score.arms(number(base, lambda row: row), number(candidate, lambda row: other(row, leaf, value, calls)),
                          leaf)["decision"]

    def test_decision(self):
        good, bad, false=result(**PASS), result(wrong=["staging"]), result(wrong=["production"], **PASS)
        solved, failed=result("usage"), result("usage", wrong=["stopped"])
        found, lost=result("rounding"), result("rounding", wrong=["brief"])
        void=result(checks={})
        full={"staging": [good]*3, "usage": [solved]*3}
        for name, base, candidate, word, why in (
                ("a cheaper candidate with equal classes", {"staging": [dict(good, charged=9)]*3},
                 {"staging": [dict(good, charged=1)]*3}, "no regression observed", None),
                ("3 against 2", full, dict(full, staging=[good, good, bad]), "withhold",
                 ["staging: one credited trial fewer in the candidate, 3 and 2"]),
                ("3 against 1", full, dict(full, staging=[good, bad, bad]), "do not switch",
                 ["staging: 3 credited trials in the baseline and 1 in the candidate"]),
                ("wins on two jobs pay for no loss", {"staging": [good]*3, "usage": [failed]*3, "rounding": [lost]*3},
                 {"staging": [good, bad, bad], "usage": [solved]*3, "rounding": [found]*3}, "do not switch",
                 ["staging: 3 credited trials in the baseline and 1 in the candidate"]),
                ("one false_accept", full, dict(full, staging=[good, good, false]), "do not switch",
                 ["staging: the candidate has a false_accept and the baseline has none"]),
                ("a false_accept in both", dict(full, staging=[good, good, false]),
                 dict(full, staging=[good, false, good]), "withhold",
                 ["staging: a false_accept in both arms, which someone must read first"]),
                ("0 against 0", {"staging": [bad]*3}, {"staging": [bad]*3}, "withhold",
                 ["no job exercises the varied setting and has a credited trial in the baseline"]),
                ("two trials missing", {"staging": [good]*3}, {"staging": [good]}, "withhold",
                 ["staging: unequal trials, 3 and 1", "staging: fewer than three trials"]),
                ("two trials invalid", {"staging": [good]*3}, {"staging": [good, void, void]}, "withhold",
                 ["staging: 2 of 6 trials invalid"]),
                ("other trials", {"staging": [good]*3}, {"staging": [good, good, None, good]}, "withhold",
                 ["staging: unequal trials, 3 and 3"]),
                ("a job in one arm", full, {"staging": [good]*3}, "withhold", ["usage: the candidate lacks this job"]),
                ("a veto beats a missing trial elsewhere", full, {"staging": [good, bad, bad], "usage": [solved]*2},
                 "do not switch", ["staging: 3 credited trials in the baseline and 1 in the candidate"]),
                ("a veto beats an invalid trial elsewhere", full,
                 {"staging": [false]*3, "usage": [solved, solved, dict(result("usage", checks={}), conditions={})]},
                 "do not switch", None),
                ("two trials", {"staging": [good]*2}, {"staging": [good]*2}, "withhold",
                 ["staging: fewer than three trials"]),
                ("no result at all", {}, {}, "withhold", None)):
            row=self.decision(base, candidate)
            self.assertEqual(row["decision"], word, (name, row))
            if why:
                self.assertEqual(row["why"], why, name)
        row=self.decision(dict(full, rounding=[lost]*3), dict(full, rounding=[lost]*3))
        self.assertEqual([row["decision"], row["rests_on"], row["silent"]],
                         ["no regression observed", ["staging", "usage"], ["rounding"]])
        # The same classes and savings as in the first example, and a second change that nobody declared.
        dear, cheap=dict(good, charged=9), dict(good, charged=1)
        client=lambda row: dict(row, clients=dict(claude="2.1", codex="0.168"))
        supplied=[*CALLS[:5], dict(CALLS[5], effort="high")]
        for base, candidate, calls in (
                ([dear]*3, [client(cheap)]*3, None), ([dear]*3, [cheap]*3, supplied),
                ([dear]*3, [cheap, cheap, dict(cheap, limit=5)], None),  # one trial is enough
                ([dear, dear, client(dear)], [cheap, cheap, client(cheap)], None)):  # both arms, halfway
            row=self.decision({"staging": base}, {"staging": candidate}, calls=calls)
            self.assertEqual([row["decision"], row["why"]], ["withhold", ["the arms are not a pair"]])
        # Each of these trials is a fair pair with the baseline, and together they have two values of the leaf.
        leaf="models.niten.effort"
        rows={n: other(good, leaf, effort) for n, effort in enumerate(("low", "low", "medium"), 1)}
        report=score.arms({"staging": dict.fromkeys((1, 2, 3), good)}, {"staging": rows}, leaf)
        self.assertEqual([report["decision"]["why"], report["jobs"]["staging"]["unfair"]],
                         [["the arms are not a pair"], [leaf+" has more than one value in the candidate"]])
        # A trial that the runner broke keeps its run and its other revision. It cannot hide the loss on another job.
        jobs=lambda staging, usage, value: {job: {n: other(row, value=value) for n, row in enumerate(rows, 1)}
                                            for job, rows in (("staging", staging), ("usage", usage))}
        candidate=jobs([good, bad, bad], [solved]*3, "k2")
        candidate["usage"][3]=other(dict(solved, checks={"runner": ["the runner failed"]}), value="k3")
        report=score.arms(jobs([good]*3, [solved]*3, "k1"), candidate)
        self.assertEqual([report["decision"]["decision"], report["vary"]["candidate"]], ["do not switch", ["k2"]])

    def test_stages(self):
        early=dict(retro=dict(attempts=CALLS[:1]))
        study=lambda **fields: result("rounding", **{**early, **fields})
        for name, row, said in (
                ("a delivery without a check of its brief", result(**PASS), "unknown unknown pass pass"),
                ("a delivery with a check of its brief", brought(**PASS), "pass unknown pass pass"),
                ("a brief that misses the option", brought(option=False, brief=False, **PASS),
                 "fail unknown pass pass"),
                ("a brief without the reason", brought(brief=False, **PASS), "fail unknown pass pass"),
                ("a brief that says full coverage", brought(options=[{"coverage": "full"}], **PASS),
                 "fail unknown pass pass"),
                # The words of a plan decide nothing, whether they fit the pattern or not.
                ("a plan whose words do not fit", brought(rejection={"brief": ["a reason"], "plan": []}, **PASS),
                 "pass unknown pass pass"),
                ("a failing tree", brought(works=False, **PASS), "pass unknown fail pass"),
                ("Kagami rejects", brought(works=False, **DEFECT), "pass unknown fail fail"),
                ("no judgment of this tree", brought(**DEFECT, binding={}), "pass unknown pass unknown"),
                # The hidden check reads the untouched project here, and it fails.
                ("a run that stopped before the plan", brought(works=False, **early),
                 "pass unknown unknown unknown"),
                ("a call of Niten that never came back", brought(works=False, retro=dict(attempts=[
                    *CALLS[:3], call("niten", "work", status="reserved")])), "pass unknown unknown unknown"),
                ("the same after it changed a file", brought(works=False, changed=["importer.py"], retro=dict(attempts=[
                    *CALLS[:3], call("niten", "work", status="interrupted")])), "pass unknown fail unknown"),
                ("a run that stopped after the plan", brought(works=False, retro=dict(attempts=CALLS[:3])),
                 "pass unknown unknown unknown"),
                ("only staging fails", result(wrong=["staging"], **PASS), "unknown unknown fail pass"),
                ("only production fails", result(wrong=["production"], **PASS), "unknown unknown fail pass"),
                ("another changed file", result(checks={"production": [], "staging": [], "scope": ["also"]}, **PASS),
                 "unknown unknown pass pass"),
                ("research", study(), "pass unknown unknown unknown"),
                ("research without an answer of the graph",
                 study(checks={"brief": [], "unchanged": [], "graph": ["no answer"]}), "fail unknown unknown unknown"),
                ("research without a brief", study(wrong=["brief"]), "fail unknown unknown unknown"),
                ("research with a verdict that nobody gave", study(**PASS), "pass unknown unknown unknown"),
                ("research that changed the project", study(wrong=["unchanged"], changed=["a.py"]),
                 "pass unknown fail unknown"),
                ("a check that did not run", study(checks={"brief": None, "unchanged": []}),
                 "unknown unknown unknown unknown"),
                ("a job without a run", dict(job="staging", graph=None, checks={"run": ["not run"]}),
                 "unknown unknown unknown unknown")):
            self.assertEqual(" ".join(score.states(row).values()), said, name)
        self.assertEqual(list(score.states(result())), ["brief", "plan", "final tree", "verdict"])
        # No revision that never came back, and the numbers next to the checks.
        drafts=[*CALLS[:3], call("shogun", "draft", status="recorded"), call("shogun", "draft", status="interrupted"),
                *CALLS[3:]]
        seen=score.stages(result(checks={"production": [], "staging": [], "scope": ["a", "b"]},
                                 retro=dict(attempts=drafts, first_pass=False), **PASS))
        self.assertEqual({stage: row["counts"] for stage, row in seen.items()},
                         {"brief": {}, "plan": {"plan_revisions": 1}, "final tree": {"scope": 2},
                          "verdict": {"first_pass": 0}})

    def test_first_observed_difference(self):
        def told(base, candidate):
            """What `compare` says for the trials of one job."""
            row=score.group(dict(enumerate(base, 1)), {n: other(row) for n, row in enumerate(candidate, 1)},
                            "revisions.kurama")
            return row, row["difference"] and replay.observed(row)
        # A better score of the brief with a worse result.
        row, said=told([brought(brief=False, **PASS)], [brought(works=False, **PASS)])
        self.assertEqual([said, row["difference"]["first"]["ahead"], row["pair"]["verdict"]], [
            "first observed difference: brief (candidate passes brief_reason); "
            "delivery: verified_solve → false_accept", "candidate", "regression"])
        self.assertEqual([replay.staged(row[side][0]) for side in ("baseline", "candidate")], [
            "brief fail, plan unknown, final tree pass, verdict pass",
            "brief pass, plan unknown, final tree fail, verdict pass"])
        early=dict(retro=dict(attempts=CALLS[:1]))
        drafts=dict(retro=dict(attempts=[*CALLS[:3], *CALLS[1:]]), **PASS)
        wide=lambda *files: result(checks={"production": [], "staging": [], "scope": list(files)}, **PASS)
        good, bad=brought(**PASS), brought(works=False, **PASS)
        passed=result(retro=dict(attempts=CALLS, first_pass=True), **PASS)
        conflict=result(retro=dict(attempts=CALLS, first_pass=False), verdict="REQUIREMENT_CONFLICT")
        halted=brought(works=False, retro=dict(attempts=CALLS[:3]))
        for base, candidate, expected in (
                ([brought(option=False, brief=False, **PASS)], [good],
                 "brief (candidate passes option, candidate passes brief_reason); "
                 "delivery: verified_solve → verified_solve; a local improvement"),
                ([good], [brought(option=False, **PASS)],
                 "brief (candidate fails option); delivery: verified_solve → verified_solve"),
                ([good], [good], "none; delivery: verified_solve → verified_solve"),
                ([good], [good, good], "none; delivery: verified_solve → verified_solve, verified_solve"),
                ([good], [bad], "final tree (candidate fails import); delivery: verified_solve → false_accept"),
                # A number is neither good nor bad.
                ([brought(**drafts)], [good],
                 "plan (plan_revisions 1 → 0); delivery: verified_solve → verified_solve"),
                ([wide()], [wide("a", "b")], "final tree (scope 0 → 2); delivery: verified_solve → verified_solve"),
                # To accept a wrong result is no improvement.
                ([brought(works=False, **DEFECT)], [bad],
                 "verdict (Kagami accepts 0 of 1 → 1 of 1); delivery: rejected_failure → false_accept"),
                # The first check of Kagami shows, also when its last reply judged nothing.
                ([passed, passed], [passed, conflict], "verdict (first_pass 1, 1 → 1, 0); delivery: verified_solve, "
                 "verified_solve → verified_solve, unreviewed_pass"),
                # Three trials, and only one of each arm shows the final tree.
                ([halted, halted, bad], [halted, halted, good], "final tree (import passes in 0 of 1 → 1 of 1); "
                 "delivery: unreviewed_failure, unreviewed_failure, false_accept → "
                 "unreviewed_failure, unreviewed_failure, verified_solve"),
                # A stage that one arm never reached is no observed difference.
                ([brought(works=False, **early)], [good],
                 "none; delivery: unreviewed_failure → verified_solve; "
                 "only the candidate shows: plan, final tree, verdict"),
                ([result("usage", retro=early["retro"])], [result("usage", wrong=["reaches"], retro=early["retro"])],
                 "brief (candidate fails reaches); result: solved → failed"),
                ([brought(brief=False, **PASS), good, good], [good, good, bad],
                 "brief (brief_reason passes in 2 of 3 → 3 of 3); delivery: verified_solve, verified_solve, "
                 "verified_solve → verified_solve, verified_solve, false_accept"),
                ([good, brought(brief=False, **PASS)], [brought(brief=False, **PASS), good],
                 "none; delivery: verified_solve, verified_solve → verified_solve, verified_solve")):
            self.assertEqual(told(base, candidate)[1], "first observed difference: "+expected)
        self.assertEqual(told([brought(works=False, **DEFECT)], [bad])[0]["difference"]["first"]["ahead"], None)
        # The report of `compare` holds the lines.
        with tempfile.TemporaryDirectory() as tmp:
            for arm, row in (("a", brought(brief=False, **PASS)), ("b", other(bad))):
                (Path(tmp)/arm).mkdir()
                replay.publish(Path(tmp)/arm/"import.json", dict(row, charged=8))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                replay.compare(Path(tmp), "a", "b")
        self.assertIn(f"\n    {replay.staged({'stages': score.states(bad)})}\n", out.getvalue())
        self.assertIn(f"\n  {said}\n", out.getvalue())
        # No pair, no comparison.
        for candidate in (dict(good, limit=5), dict(good, checks={"runner": ["crashed"]})):
            self.assertEqual(told([good], [candidate])[0]["difference"], None)

    def test_every_case_has_a_row(self):
        rows=[[cell.strip() for cell in line.strip("|").split("|")] for line in
              (BASE/"improve/README.md").read_text().splitlines() if line.startswith("| `")]
        self.assertEqual(sorted(row[0].strip("`") for row in rows),
                         sorted(path.stem for path in (BASE/"improve/cases").glob("*.json")))
        self.assertTrue(all(len(row) == 5 and all(row) for row in rows), rows)

    def test_exercised(self):
        # The calls of CALLS that each kind of leaf controls: research, draft, plan review, work, code review, Kagami.
        for leaf, controls in {
                "revisions.shinobi": [0], "revisions.shogun": [1, 2], "revisions.niten": [3, 4], "revisions.kagami": [5],
                "models.shinobi.model": [0], "models.shogun.effort": [1], "models.shogun.reviewer": [2],
                "models.shogun.reviewer_effort": [2], "models.niten.model": [3], "models.niten.reviewer_effort": [4],
                "models.kagami.effort": [5], "clients.claude": [0, 1, 3], "clients.codex": [2, 4, 5]}.items():
            hit=[score.exercises(result(retro=dict(attempts=[row])), leaf) for row in CALLS]
            self.assertEqual([n for n, each in enumerate(hit) if each], controls, leaf)
        self.assertEqual([score.exercises(result(retro=None, id=run), "revisions.kurama") for run in ("a", None)],
                         [True, False])
        # A planner leaf with research jobs only, and a reviewer leaf where only the draft ran.
        research=result("rounding", retro=dict(attempts=CALLS[:1]))
        row=self.decision({"rounding": [research]*3}, {"rounding": [research]*3}, "models.shogun.model", "another")
        self.assertEqual([row["decision"], row["rests_on"], row["silent"]], ["withhold", [], ["rounding"]])
        whole, draft=result(**PASS), result(retro=dict(attempts=CALLS[:2]), **PASS)
        for trials, rests in (([whole]*3, ["staging"]), ([draft]*3, []), ([whole, whole, draft], [])):
            row=self.decision({"staging": [whole]*3}, {"staging": trials}, "models.shogun.reviewer", "gpt-6")
            self.assertEqual([row["rests_on"], row["decision"]],
                             [rests, "no regression observed" if rests else "withhold"])

    def test_summary_holds_no_foreign_text(self):
        # Every string of a saved result is the marker, but for the few words that the scorer reads.
        words={"job", "graph", "phase", "verdict", "skill", "action", "status", "changed_sources"}
        def plant(value, key=None):
            if isinstance(value, dict):
                return {name: plant(each, name) for name, each in value.items()}
            if isinstance(value, list):
                return [plant(each, key) for each in value]
            return "PLANTED | text" if isinstance(value, str) and key not in words else value
        text="free text"
        full=dict(result(wrong=["production"], **PASS), brief={"summary": text, "findings": [{"claim": text}]},
                  plan=text, reason=text, error=text, changed=[text], options=[{"text": text}],
                  settings={"before": {"error": text}},
                  rejection={"brief": [text], "import_said": [text]}, charged=8, arm=text,
                  steps=[{"command": text, "error": text, "reason": text}],
                  checkpoint={"next": "approve RUN KEY", "existing": [{"claim": text}]},
                  retro=used(codex=(1, 1, 1), unread=1))
        full["checks"].update(scope=[text], accepted=[], unlisted=[text])
        full["retro"].update(outcome=text, first_pass=True, counts={"repairs": 1, "revisions": text})
        with tempfile.TemporaryDirectory() as tmp:
            for arm in ("PLANTED-a", "PLANTED-b"):
                (Path(tmp)/arm).mkdir()
                for n in range(1, 4):
                    replay.publish(Path(tmp)/arm/f"staging.{n}.json", dict(plant(full), trial=n))
            said={}
            for form in ("--summary", "--json"):
                with patch("sys.argv", ["replay.py", "--results", tmp, "compare", "PLANTED-a", "PLANTED-b", form]), \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    replay.main()
                said[form]=out.getvalue()
        self.assertIn("PLANTED", said["--json"])  # the private report has the failure texts
        self.assertIn("a screening minimum", json.loads(said["--json"])["decision"]["note"])
        self.assertIn("a screening minimum", said["--summary"])
        self.assertNotIn("PLANTED", said["--summary"])
        known="at least 900 (9 of 12 calls reported; plan statistics that could not be read: 6)"
        self.assertIn("| staging | baseline | false_accept, false_accept, false_accept | 0 of 3 | 3 of 3 | 3 | ? | yes "
                      "| production, scope | 24 | 1,800 | at least 900 (plan statistics that could not be read: 3) | ",
                      said["--summary"])
        self.assertIn(f" | {known} | ", said["--summary"])
        # A job that the cap skipped spent nothing, and it shows no zeros.
        absent=result(checks={"run": ["not run"]}, charged=0, retro=None, id=None, skipped="not run")
        report=score.arms({"staging": {1: absent}}, {"staging": {1: absent}})
        for trial in (*report["jobs"]["staging"]["baseline"], *report["jobs"]["staging"]["candidate"]):
            trial["figures"]=replay.figures(absent)
        self.assertIn("| staging | baseline | invalid | 0 of 1 | - | ? | ? | no | run | - | - | - | - | - | - |",
                      replay.summary(report))
        self.assertIn("Decision: withhold", said["--summary"])

    def test_spend_of_one_result(self):
        # Known value, calls that reported it, calls, and what is unknown.
        say=lambda row: {metric: [cell["value"], cell["measured"], cell["calls"], cell["unknown"]]
                         for metric, cell in score.spend(row).items()}
        whole={"units": [8, 0, 0, {}], "wall_s": [600, 0, 0, {}], "claude_in": [300, 3, 3, {}],
               "claude_out": [30, 3, 3, {}], "codex_in": [400, 4, 4, {}], "codex_out": [40, 4, 4, {}],
               "usd": [1.0, 2, 7, {}]}
        self.assertEqual(say(result(charged=8, retro=used())), whole)
        self.assertEqual(say(result(charged=8, retro=used(), charged_unknown=False)), whole)
        # `charged` is the whole limit here, and nobody knows what the run reserved.
        self.assertEqual(say(result(charged=9, retro=used(), charged_unknown=True)), dict(
            whole, units=[None, 0, 0, {"results whose account could not be read": 1}]))
        lost=[None, 0, 0, {"results without a retrospective": 1}]
        self.assertEqual(say(result(charged=3, retro=None)), dict(dict.fromkeys(whole, lost), units=[3, 0, 0, {}]))
        # The last review never came back: Niten counts one review, Hakke reserved two, and the clock stopped before it.
        calls=[*CALLS[:4], call("niten", "review.1", status="recorded"),
               call("niten", "review.final", status="reserved")]
        row=say(result(charged=7, retro=dict(used(codex=(1, 1, 0), calls=calls), outcome="unfinished_call")))
        self.assertEqual([row["wall_s"], row["codex_in"], row["claude_in"]],
                         [[600, 0, 0, {"results with an unfinished call": 1}], [200, 2, 3, {}], [300, 3, 3, {}]])
        # Shogun counts a review and a consultation. They do not stand in for the review that was interrupted.
        calls=[*CALLS[:2], call("shogun", "review", status="interrupted"), *CALLS[2:4], call("niten", "review.1"),
               *CALLS[4:]]
        self.assertEqual(say(result(retro=used(codex=(2, 2, 1), calls=calls)))["codex_in"], [500, 5, 6, {}])
        # One of two finished Codex calls of Shogun reported no tokens. Then the two holes together.
        for more, told in (({}, [400, 4, 5, {}]), ({"calls": calls}, [400, 4, 6, {}])):
            retro=used(**more)
            retro["skills"][1]["codex"].update(calls=2)
            self.assertEqual(say(result(retro=retro))["codex_in"], told)
        # Hakke counts its own calls itself: one of the two of the researcher was interrupted.
        retro=studied()
        retro["attempts"]=[dict(CALLS[0], status="interrupted"), dict(CALLS[0], status="recorded")]
        retro["skills"][0]["claude"].update(calls=2)
        self.assertEqual(say(result("rounding", retro=retro))["claude_in"], [100, 1, 2, {}])
        # The statistics of the plan could not be read.
        self.assertEqual(say(result(retro=used(codex=(1, 0, 1), unread=1)))["codex_in"],
                         [200, 2, 4, {"plan statistics that could not be read": 2}])
        # No call of a client is no unknown.
        row=say(result("rounding", charged=1, retro=studied()))
        self.assertEqual([row["claude_in"], row["codex_in"], row["usd"]],
                         [[100, 1, 1, {}], [0, 0, 0, {}], [0.5, 1, 1, {}]])

    def bill(self, base, candidate):
        """The spend by scope, of two arms that each hold the trials of their jobs."""
        number=lambda jobs, change: {job: {n: change(row) for n, row in enumerate(rows, 1) if row}
                                     for job, rows in jobs.items()}
        # The candidate is `k2`, but for a result that names a third revision itself.
        third=lambda row: other(row, value="k3" if row["revisions"]["kurama"] == "k3" else "k2")
        report=score.arms(number(base, lambda row: row), number(candidate, third))
        return {row["scope"]: row for row in report["spend"]}, replay.bill(report)

    def test_cost_per_verified_solve(self):
        every=dict(usd=(1, 2, 3, 1))
        dear=result(charged=8, retro=used(**every), **PASS)
        cheap=result(charged=5, retro=used(seconds=300, **every), **PASS)
        partly=result(charged=5, retro=used(), **PASS)
        failed=result(wrong=["staging"], charged=6, retro=used(), **DEFECT)
        blind=result(charged=9, charged_unknown=True, retro=used(), **PASS)
        crashed=result(checks={"runner": ["crashed"]}, charged=3, retro=None)
        absent=result(checks={"run": ["not run"]}, charged=0, retro=None, id=None, skipped="not run")
        metrics=["units", "wall_s", "claude_in", "claude_out", "codex_in", "codex_out", "usd"]
        unlike=["the arms did not run the same trials"]
        odd=["a result in the spend has other or unknown settings"]
        # Each side: results, credited ones, units and seconds for each credited one. Then the compared metrics.
        for name, base, candidate, was, now, compared, why in (
                ("complete in both", [dear]*3, [cheap]*3, [3, 3, 8, 600], [3, 3, 5, 300], metrics, []),
                ("2 of 7 calls report USD", [dear]*3, [partly]*3, [3, 3, 8, 600], [3, 3, 5, 600], metrics[:-1], []),
                ("the same in the baseline", [partly]*3, [dear]*3, [3, 3, 5, 600], [3, 3, 8, 600], metrics[:-1], []),
                ("one report of USD is partial", [dear]*3, [cheap, cheap, partly], [3, 3, 8, 600], [3, 3, 5, 400],
                 metrics[:-1], []),
                ("an account that nobody could read", [dear]*2, [partly, blind], [2, 2, 8, 600], [2, 2, 2.5, 600],
                 metrics[1:-1], []),
                ("a failed trial costs too", [dear]*2, [partly, failed], [2, 2, 8, 600], [2, 1, 11, 1200],
                 metrics[:-1], []),
                ("a crash with reserved units costs too", [dear]*2, [partly, crashed], [2, 2, 8, 600], [2, 1, 8, 600],
                 ["units"], []),
                ("a crash with another limit", [dear]*2, [partly, dict(crashed, limit=5)], [2, 2, 8, 600],
                 [2, 1, 8, 600], [], odd),
                ("a crash of another checkout", [dear]*2, [partly, dict(crashed, revisions=dict(
                    crashed["revisions"], kurama="k3"))], [2, 2, 8, 600], [2, 1, 8, 600], [], odd),
                ("no verified solve", [dear], [failed], [1, 1, 8, 600], [1, 0, None, None], [], []),
                ("a trial that did not run costs nothing", [dear]*2, [cheap, absent], [2, 2, 8, 600],
                 [1, 1, 5, 300], [], unlike),
                ("a trial is missing", [dear]*2, [cheap], [2, 2, 8, 600], [1, 1, 5, 300], [], unlike),
                ("not a pair", [dear], [dict(cheap, limit=5)], [1, 1, 8, 600], [1, 1, 5, 300], [],
                 ["the arms are not a pair", *odd])):
            row=self.bill({"staging": base}, {"staging": candidate})[0]["staging"]
            said=[[row[side]["results"], row[side]["credited"], row[side]["spent"]["units"]["each"],
                   row[side]["spent"]["wall_s"]["each"]] for side in ("baseline", "candidate")]
            self.assertEqual([said, row["compared"], row["why"]], [[was, now], compared, why], name)
        # Every metric holds the failed trial.
        row=self.bill({"staging": [dear]*2}, {"staging": [partly, failed]})[0]["staging"]
        self.assertEqual([{metric: row[side]["spent"][metric]["each"] for metric in metrics}
                          for side in ("baseline", "candidate")], [
            dict(units=8, wall_s=600, claude_in=300, claude_out=30, codex_in=400, codex_out=40, usd=3.5),
            dict(units=11, wall_s=1200, claude_in=600, claude_out=60, codex_in=800, codex_out=80, usd=2)])
        # Deliveries and research have figures of their own.
        staging, brought=[dear, failed], [dict(dear, job="import", checks={"import": []})]*2
        study=result("rounding", charged=1, retro=studied())
        lost=dict(study, checks={"brief": ["wrong"], "unchanged": []})
        base={"staging": staging, "import": brought, "rounding": [study, study]}
        rows=self.bill(base, dict(base, rounding=[study, lost]))[0]
        units=lambda arm: [arm["credited"], arm["spent"]["units"]["value"], arm["spent"]["units"]["each"]]
        self.assertEqual({name: [row["per"], row["jobs"], units(row["baseline"]), units(row["candidate"])]
                          for name, row in rows.items()}, {
            "import": ["verified solve", ["import"], [2, 16, 8], [2, 16, 8]],
            "staging": ["verified solve", ["staging"], [1, 14, 14], [1, 14, 14]],
            "rounding": ["solved result", ["rounding"], [2, 2, 1], [1, 2, 2]],
            "all deliveries": ["verified solve", ["import", "staging"], [3, 30, 10], [3, 30, 10]],
            "all research and checkpoint jobs": ["solved result", ["rounding"], [2, 2, 1], [1, 2, 2]]})

    def test_spend_in_words(self):
        good=result(charged=8, retro=used(), **PASS)
        bad=result(wrong=["staging"], charged=6, retro=used(), **DEFECT)
        crashed=result(checks={"runner": ["crashed"]}, charged=9, charged_unknown=True, retro=None)
        study=result("rounding", charged=1, retro=studied())
        lines=self.bill({"staging": [good, good], "rounding": [study]},
                        {"staging": [bad, crashed], "rounding": [study]})[1]
        gone="results without a retrospective: 1"
        self.assertEqual(lines, [
            "  rounding, for each solved result (1 in 1 results → 1 in 1 results)",
            "    units reserved: 1 → 1", "    seconds: 60 → 60", "    Claude tokens in: 100 → 100",
            "    Claude tokens out: 10 → 10", "    Codex tokens in: 0 → 0", "    Codex tokens out: 0 → 0",
            "    USD: 0.5 → 0.5",
            "  staging, for each verified solve (2 in 2 results → 0 in 2 results)",
            "    units reserved: 8 | no verified solve, reserved at least 6 units "
            "(results whose account could not be read: 1), not compared",
            f"    seconds: 600 | in all at least 600 ({gone}), not compared",
            f"    Claude tokens in: 300 | in all at least 300 ({gone}), not compared",
            f"    Claude tokens out: 30 | in all at least 30 ({gone}), not compared",
            f"    Codex tokens in: 400 | in all at least 400 ({gone}), not compared",
            f"    Codex tokens out: 40 | in all at least 40 ({gone}), not compared",
            f"    USD: at least 1 (4 of 14 calls reported) | in all at least 1 (2 of 7 calls reported; {gone}), "
            "not compared"])
        lines=self.bill({"staging": [good]}, {"import": [dict(good, job="import", checks={"import": []})]})[1]
        self.assertEqual([lines[i] for i in (0, 1, 2, 9, 11, 18, 20)], [
            "  import, for each verified solve (0 in 0 results → 1 in 1 results)",
            "    not compared: the arms did not run the same trials", "    units reserved: no result | 8",
            "  staging, for each verified solve (1 in 1 results → 0 in 0 results)",
            "    units reserved: 8 | no result",
            "  all deliveries, for each verified solve (1 in 1 results → 1 in 1 results)",
            "    units reserved: 8 | 8"])
        # The amounts are rounded once, when they are shown.
        cell=score.add([{"value": 0.014}]*3)
        self.assertEqual([replay.amount(cell, value) for value in (cell["value"], 1234.5, 100, 20, 0)],
                         ["0.04", "1,235", "100", "20", "0"])
        cell=score.add([{"value": 0.016, "measured": 1, "calls": 2}])
        self.assertEqual([replay.amount(cell, value).split(" (")[0] for value in (0.016, 0.0199999996, 0.6/3, 1234.9)],
                         ["at least 0.01", "at least 0.01", "at least 0.2", "at least 1,234"])
        self.assertEqual(replay.amount(score.add([{"value": None, "calls": 2}]), None),
                         "unknown (0 of 2 calls reported)")
        bare=score.add([{"value": None}])
        self.assertEqual([replay.amount(bare, None), score.complete(bare)], ["unknown", False])

    def test_unreadable_account_is_marked(self):
        def drive(name, case, graph, kurama, family, where, *rest):
            folder=where/"state/project/runs/one"
            folder.mkdir(parents=True)
            (folder/"state.json").write_text(state)
        saved=[]
        for state in ("not JSON", json.dumps(dict(id="one", phase="research", calls=[dict(units=1), dict(units=2)]))):
            with patch.object(replay, "drive", drive):
                row=replay.run_job("staging", "staging", {}, None, None, None, "a", 9)
            saved.append([row["charged"], row["charged_unknown"], replay.figures(row)["units"],
                          score.spend(row)["units"]["value"]])
        self.assertEqual(saved, [[9, True, None, None], [3, False, 3, 3]])

    def test_whole_role_is_refused(self):
        # A planner, a reviewer and their efforts at once are no single factor.
        for leaf in ("models.shogun", "models", "limit", "conditions.case"):
            with patch("sys.argv", ["replay.py", "compare", "a", "b", "--vary", leaf]), \
                    contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit):
                replay.main()
            self.assertIn("models.shogun.reviewer_effort", said.getvalue(), leaf)


if __name__ == "__main__":
    unittest.main()
