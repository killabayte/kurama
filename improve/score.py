"""What a saved result of improve/replay.py says: the class of one result and the verdict on a pair.

Pure functions over the JSON of a result. They read no file, start no process and decide nothing in Hakke.

A class joins two facts. H: every outcome check that the case expects is there and passes. K: Kagami's judgment as
Hakke applied it, and only when it is about the tree that the hidden checks saw. The class is mechanical: it does not
say why a run stopped, and `false_accept` and `false_reject` are disagreements to read, not findings.
"""
KINDS = {**dict.fromkeys(("production", "staging", "import", "brief", "unchanged", "reaches", "stopped"), "outcome"),
         "accepted": "acceptance",
         **dict.fromkeys(("option", "rejected_with_reason", "graph", "scope"), "diagnostic"),
         **dict.fromkeys(("run", "runner"), "harness")}
# The outcome checks that a result of each case in improve/cases must hold.
EXPECTED = {"staging": ("production", "staging"), "import": ("import",), "rounding": ("brief", "unchanged"),
            "usage": ("reaches", "stopped", "unchanged")}
DELIVERY = ("staging", "import")  # the cases that Kagami judges
REJECTED = ("IMPLEMENTATION_DEFECT", "PLAN_DEFECT", "RESEARCH_GAP")
IDENTITY = ("version", "result_sha256")
CLASSES = {(True, "accepted"): "verified_solve", (True, "rejected"): "false_reject", (True, "none"): "unreviewed_pass",
           (False, "accepted"): "false_accept", (False, "rejected"): "rejected_failure",
           (False, "none"): "unreviewed_failure"}
RANKS = {"verified_solve": 3, "solved": 3, "false_reject": 2, "unreviewed_pass": 2, "rejected_failure": 1,
         "unreviewed_failure": 1, "failed": 1, "false_accept": 0}


def binding(result):
    """Is Kagami's judgment about the tree that the hidden checks saw? `bound`, `unbound` or `unknown`."""
    facts = result.get("binding") or {}
    niten, judged = facts.get("niten") or {}, facts.get("judged") or {}
    if not niten.get("status"):
        return "unknown"
    if niten["status"] != "complete" or niten.get("changed_sources"):
        return "unbound"
    if niten.get("changed_sources") is None or not all(side.get(key) for side in (niten, judged) for key in IDENTITY):
        return "unknown"
    return "bound" if all(niten[key] == judged[key] for key in IDENTITY) else "unbound"


def judgment(result):
    """Kagami's judgment as Hakke applied it: `accepted`, `rejected` or `none`. A result that was saved before the
    runner recorded a binding keeps its judgment."""
    if "binding" in result and binding(result) != "bound":
        return "none"
    if result.get("phase") == "done" and result.get("verdict") == "PASS":
        return "accepted"
    return "rejected" if result.get("verdict") in REJECTED else "none"


def judge(result):
    """The class of one result, what it rests on and the failed checks by kind."""
    case, checks = result["job"], result.get("checks") or {}
    if result.get("graph"):  # `rounding-stale` is the case `rounding` with another graph
        case = case.removesuffix("-"+result["graph"])
    failed = {}
    for check, wrong in checks.items():
        if wrong:
            failed.setdefault(KINDS.get(check, "diagnostic"), {})[check] = wrong
    expected = EXPECTED.get(case, ())
    missing = [check for check in expected if checks.get(check) is None]
    holds = not missing and not any(checks[check] for check in expected)
    row = {"class": None, "failed": failed, "missing": missing}
    if case in DELIVERY:
        row.update(verdict=result.get("verdict"), judgment=judgment(result), binding=binding(result))
    if not expected or missing or "harness" in failed:
        row["class"] = "invalid"
    elif case in DELIVERY:
        row["class"] = CLASSES[holds, row["judgment"]]
    else:
        row["class"] = "solved" if holds else "failed"
    if row["class"] in ("false_accept", "false_reject"):
        named = expected if holds else failed["outcome"]
        row["note"] = (f"Kagami {row['judgment']} this result and the hidden checks {'pass' if holds else 'fail'}: "
                       f"{', '.join(named)}. Either can be wrong. Read the saved evidence before you act on it.")
    return row


def unlike(base, candidate):
    """What two results do not share, so that a difference between them says nothing about the checkout."""
    def same(key, *names):
        return all((base.get(key) or {}).get(name) == (candidate.get(key) or {}).get(name) for name in names)
    return [word for word, equal in (
        ("sibling or fixture revisions", same("revisions", "shinobi", "shogun", "niten", "kagami", "fixture")),
        ("budgets", base.get("limit") == candidate.get("limit")),
        ("model profiles", base.get("models") == candidate.get("models")),
        ("clients", base.get("clients") == candidate.get("clients"))) if not equal]


def compare(base, candidate):
    """Both results of a job, judged, and the verdict on the pair by quality alone. None is a job without a result."""
    sides = {"baseline": base and judge(base), "candidate": candidate and judge(candidate)}
    why = [f"the {side} {'is invalid' if row else 'was not run'}" for side, row in sides.items()
           if not row or row["class"] == "invalid"]
    if not why and unlike(base, candidate):
        why = ["different "+", ".join(unlike(base, candidate))]
    if why:
        return {**sides, "pair": {"verdict": "no pair", "why": why}}
    was, now = (row["class"] for row in sides.values())
    step = RANKS[now]-RANKS[was]
    return {**sides, "pair": {"verdict": "regression" if step < 0 else "improvement" if step else "same",
                              "from": was, "to": now}}
