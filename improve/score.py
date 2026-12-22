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
CREDITED = ("verified_solve", "solved")
SCREENING = "Three trials for each job are a screening minimum. They can refute a switch and cannot prove one."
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
                              "from": was, "to": now}}


def exercises(result, leaf):
    """Did this trial call the role or the client that the leaf controls? A draft of Shogun says nothing about its
    reviewer. Any call counts for the revision of a skill, and the run itself for the revision of Kurama."""
    part, name, *key = leaf.split(".")
    if leaf == "revisions.kurama":
        return bool(result.get("id"))
    if part == "revisions":
        return any(row["skill"] == name for row in attempts(result))
    if part == "clients":
        codex = [row["skill"] == "kagami" or role(row).endswith(".reviewer") for row in attempts(result)]
        return (name == "codex") in codex
    name += ".reviewer" if key[0].startswith("reviewer") else ".model"
    return any(role(row) == name for row in attempts(result))


def group(base, candidate, leaf, mixed=()):
    """One job of two arms, each its results by trial number: every trial judged, and what the decision needs."""
    rows = {side: [{"trial": n, **judge(trials[n])} for n in sorted(trials)]
            for side, trials in (("baseline", base), ("candidate", candidate))}
    both = [*base.values(), *candidate.values()]
    # An invalid trial is no evidence, so it cannot make the others unfair. It holds the decision back by itself.
    valid = [[trials[row["trial"]] for row in rows[side] if row["class"] != "invalid"]
             for side, trials in (("baseline", base), ("candidate", candidate))]
    why = [text for old in valid[0] for new in valid[1] for text in unfair(old, new, leaf)]
    found = {**rows, "credited": {side: sum(row["class"] in CREDITED for row in rows[side]) for side in rows},
             "exercised": bool(base and candidate) and all(exercises(result, leaf) for result in both),
             "unfair": list(dict.fromkeys([*mixed, *why])),
             # These roles ran and their client named no model for some call.
             "unreported": sorted({role(row) for result in both for row in attempts(result)
                                   if not row.get("reported_models")})}
    if max(len(base), len(candidate)) == 1:
        one = [next(iter(trials.values()), None) for trials in (base, candidate)]
        found["pair"] = compare(*one, leaf, mixed)["pair"]
    return found


def decide(jobs):
    """The decision on the candidate, from the classes alone. Nothing is averaged over jobs. It can refute a switch and
    never proves one, so it never says "switch"."""
    if any(row["unfair"] for row in jobs.values()):
        return {"decision": "withhold", "why": ["the arms are not a pair"], "rests_on": [], "silent": sorted(jobs),
                "note": SCREENING}
    veto, hold = [], []
    for name, row in jobs.items():
        base, candidate = row["baseline"], row["candidate"]
        invalid = sum(trial["class"] == "invalid" for trial in base+candidate)
        accepted = [any(trial["class"] == "false_accept" for trial in side) for side in (base, candidate)]
        was, now = row["credited"]["baseline"], row["credited"]["candidate"]
        if not base or not candidate:
            hold.append(f"{name}: the {'candidate' if base else 'baseline'} lacks this job")
            continue
        equal = [trial["trial"] for trial in base] == [trial["trial"] for trial in candidate]
        # A missing or an invalid trial is no lost solve.
        if equal and not invalid:
            if accepted == [False, True]:
                veto.append(f"{name}: the candidate has a false_accept and the baseline has none")
            if was-now >= 2:
                veto.append(f"{name}: {was} credited trials in the baseline and {now} in the candidate")
            if was-now == 1:
                hold.append(f"{name}: one credited trial fewer in the candidate, {was} and {now}")
        if invalid:
            hold.append(f"{name}: {invalid} of {len(base+candidate)} trials invalid")
        if not equal:
            hold.append(f"{name}: unequal trials, {len(base)} and {len(candidate)}")
        if min(len(base), len(candidate)) < 3:
            hold.append(f"{name}: fewer than three trials")
        if all(accepted):
            hold.append(f"{name}: a false_accept in both arms, which someone must read first")
    rests = [name for name, row in jobs.items() if row["exercised"] and row["credited"]["baseline"]]
    if not rests:
        hold.append("no job exercises the varied setting and has a credited trial in the baseline")
    word, why = (("do not switch", veto) if veto else ("withhold", hold) if hold else
                 ("no regression observed", ["no quality loss on the jobs that it rests on"]))
    return {"decision": word, "why": why, "rests_on": rests, "silent": [name for name in jobs if name not in rests],
            "note": SCREENING}


def arms(base, candidate, leaf="revisions.kurama"):
    """Two arms, each its results by job and trial: the values of the declared leaf, every job and the decision. A leaf
    with two values in one arm is no factor, so no job of it is a pair."""
    held, mixed = {}, []
    for side, rows in (("baseline", base), ("candidate", candidate)):
        # An invalid trial is no evidence here either, also when it holds a profile that Kurama refused.
        ran = [row for trials in rows.values() for row in trials.values() if judge(row)["class"] != "invalid"]
        held[side] = sorted({value for value in (settings(row)[leaf] for row in ran) if value})
        if len(held[side]) > 1 or len(set().union(*(supplied(row, leaf) for row in ran))) > 1:
            mixed.append(f"{leaf} has more than one value in the {side}")
    jobs = {job: group(base.get(job, {}), candidate.get(job, {}), leaf, mixed) for job in sorted({*base, *candidate})}
    return {"vary": {"leaf": leaf, **held}, "jobs": jobs, "decision": decide(jobs)}
