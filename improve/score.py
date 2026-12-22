"""What a saved result of improve/replay.py says: the class of one result and the verdict on a pair.

Pure functions over the JSON of a result. They read no file, start no process and decide nothing in Hakke.

A class joins two facts. H: every outcome check that the case expects is there and passes. K: Kagami's judgment as
Hakke applied it, and only when it is about the tree that the hidden checks saw. The class is mechanical: it does not
say why a run stopped, and `false_accept` and `false_reject` are disagreements to read, not findings.

Two results are a pair when they differ in one declared leaf and in nothing else that was recorded. Three words stay
apart. Requested: the profile. Supplied: what a helper says that it passed to its client. Reported: the model IDs that
the client's reply names.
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
# What one comparison can vary: one leaf, never a whole role, which could change a planner, a reviewer and an effort.
LEAVES = (*("revisions."+name for name in ("kurama", "shinobi", "shogun", "niten", "kagami")),
          *(f"models.{name}.{key}" for name in ("shinobi", "shogun", "niten", "kagami") for key in ("model", "effort")),
          *(f"models.{name}.{key}" for name in ("shogun", "niten") for key in ("reviewer", "reviewer_effort")),
          "clients.claude", "clients.codex")
CONDITIONS = tuple("conditions."+name for name in ("request", "case", "evaluator", "max_repairs", "memory_packets"))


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


def attempts(result):
    return (result.get("retro") or {}).get("attempts") or []


def role(attempt):
    """The profile entry behind one call: `shogun.model` drafts and `shogun.reviewer` reviews."""
    reviews = attempt["skill"] in ("shogun", "niten") and (attempt.get("action") or "").startswith("review")
    return attempt["skill"]+(".reviewer" if reviews else ".model")


def settings(result):
    """Every recorded setting of a result, by its leaf. None is unknown, except for `graph`."""
    def at(leaf):
        value = result
        for key in leaf.split("."):
            value = (value or {}).get(key)
        return value
    return {leaf: at(leaf) for leaf in (*LEAVES, "revisions.fixture", "limit", "graph", *CONDITIONS)}


def supplied(result, leaf):
    """What Kagami says that it passed to its client for this leaf. No provider reported it."""
    skill, _, key = leaf.rpartition(".")
    mine = attempts(result) if skill == "models.kagami" else []
    return {row[key] for row in mine if row["skill"] == "kagami" and row.get(key)}


def reported(result, leaf):
    """The model IDs that the client's replies named for this leaf."""
    mine = [row for row in attempts(result) if "models."+role(row) == leaf]
    return {model for row in mine for model in row.get("reported_models") or []}


def unfair(base, candidate, leaf):
    """Why two results are not a pair for the declared leaf. Empty: they differ in that leaf and in nothing else that
    was recorded. Requested, supplied and reported names are compared between the arms, never with each other."""
    was, now = settings(base), settings(candidate)
    passed = {name: (supplied(base, name), supplied(candidate, name)) for name in LEAVES}
    ran = {name: (reported(base, name), reported(candidate, name)) for name in LEAVES}
    unknown = [name for name in was if name != "graph" and {was[name], now[name]} & {None, ""}]
    dirty = [name for name in was if name.startswith("revisions.")
             and any(str(side[name]).endswith("+changes") for side in (was, now))]
    other = [name for name in was if name not in (leaf, *unknown) and was[name] != now[name]]
    other += ["supplied "+name for name, (old, new) in passed.items() if name != leaf and old and new and old != new]
    why = [text+", ".join(names) for text, names in (("uncommitted changes in ", dirty), ("also differs in ", other))
           if names]
    if unknown:
        why.insert(0, ", ".join(unknown)+" unknown")
    why += [f"{name} reported {', '.join(sorted(old))} and {', '.join(sorted(new))}"
            for name, (old, new) in ran.items() if name != leaf and old and new and old != new]
    if leaf not in unknown and was[leaf] == now[leaf]:
        why.append(leaf+" is the same in both arms")
    elif any(old and old == new for old, new in (passed[leaf], ran[leaf])):
        why.append(leaf+" did not take effect")
    return why


def compare(base, candidate, leaf="revisions.kurama", mixed=()):
    """Both results of a job, judged, and the verdict on the pair by quality alone. None is a job without a result.
    `mixed` holds what is wrong with an arm as a whole."""
    sides = {"baseline": base and judge(base), "candidate": candidate and judge(candidate)}
    why = [f"the {side} {'is invalid' if row else 'was not run'}" for side, row in sides.items()
           if not row or row["class"] == "invalid"]
    if not why:
        why = [*mixed, *unfair(base, candidate, leaf)]
        why = ["not a pair: "+"; ".join(why)] if why else []
    if why:
        return {**sides, "pair": {"verdict": "no pair", "why": why}}
    was, now = (row["class"] for row in sides.values())
    step = RANKS[now]-RANKS[was]
    return {**sides, "pair": {"verdict": "regression" if step < 0 else "improvement" if step else "same",
                              "from": was, "to": now,
                              # These roles ran and their client named no model for some call.
                              "unreported": sorted({role(row) for side in (base, candidate) for row in attempts(side)
                                                    if not row.get("reported_models")})}}


def arms(base, candidate, leaf="revisions.kurama"):
    """Two arms, each a result by job: the values of the declared leaf, then every job. A leaf with two values in one
    arm is no factor, so no job of it is a pair."""
    held, mixed = {}, []
    for side, rows in (("baseline", base), ("candidate", candidate)):
        # A job without a run has no settings to compare: Kurama may have refused its profile.
        ran = [row for row in rows.values() if row.get("id")]
        held[side] = sorted({value for value in (settings(row)[leaf] for row in ran) if value})
        if len(held[side]) > 1 or len(set().union(*(supplied(row, leaf) for row in ran))) > 1:
            mixed.append(f"{leaf} has more than one value in the {side}")
    return {"vary": {"leaf": leaf, **held}, "jobs": {
        job: compare(base.get(job), candidate.get(job), leaf, mixed) for job in sorted({*base, *candidate})}}
