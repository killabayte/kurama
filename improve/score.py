"""What a saved result of improve/replay.py says: the class of one result and the verdict on a pair.

Pure functions over the JSON of a result. They read no file, start no process and decide nothing in Hakke.

A class joins two facts. H: every outcome check that the case expects is there and passes. K: Kagami's judgment as
Hakke applied it, and only when it is about the tree that the hidden checks saw. The class is mechanical: it does not
say why a run stopped, and `false_accept` and `false_reject` are disagreements to read, not findings.

Two results are a pair when they differ in one declared leaf and in nothing else that was recorded. Three words stay
apart. Requested: the profile. Supplied: what a helper says that it passed to its client. Reported: the model IDs that
the client's reply names.

Spend has three kinds that never mix. Reserved: call units. Measured: seconds between the saved steps, and tokens and
USD with how many calls reported them. Unknown: what nobody recorded, which is never 0.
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
# The skills in the order of the work: Shinobi, Shogun, Niten, Kagami. Each check reads the output of one of them.
STAGES = ("brief", "plan", "final tree", "verdict")
SCREENING = "Three trials for each job are a screening minimum. They can refute a switch and cannot prove one."
# What one comparison can vary: one leaf, never a whole role, which could change a planner, a reviewer and an effort.
LEAVES = (*("revisions."+name for name in ("kurama", "shinobi", "shogun", "niten", "kagami")),
          *(f"models.{name}.{key}" for name in ("shinobi", "shogun", "niten", "kagami") for key in ("model", "effort")),
          *(f"models.{name}.{key}" for name in ("shogun", "niten") for key in ("reviewer", "reviewer_effort")),
          "clients.claude", "clients.codex")
METRICS = ("units", "wall_s", "claude_in", "claude_out", "codex_in", "codex_out", "usd")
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


def case_of(result):
    """`rounding-stale` is the case `rounding` with another graph."""
    return result["job"].removesuffix("-"+result["graph"]) if result.get("graph") else result["job"]


def judge(result):
    """The class of one result, what it rests on and the failed checks by kind."""
    case, checks = case_of(result), result.get("checks") or {}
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


def client(attempt):
    return "codex" if attempt["skill"] == "kagami" or role(attempt).endswith(".reviewer") else "claude"


def settings(result):
    """Every recorded setting of a result, by its leaf. None is unknown, except for `graph`."""
    def at(leaf):
        value = result
        for key in leaf.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        # A profile that Kurama refused can have any shape.
        return None if leaf.startswith("models.") and not isinstance(value, str) else value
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
        return any(client(row) == name for row in attempts(result))
    name += ".reviewer" if key[0].startswith("reviewer") else ".model"
    return any(role(row) == name for row in attempts(result))


def stages(result):
    """What a result shows about each stage: its `checks`, true for a pass, and its `counts`, which are neither good nor
    bad. No entry is no evidence: the run did not get there, or the case has no check for it."""
    checks = {name: not wrong for name, wrong in (result.get("checks") or {}).items() if wrong is not None}
    seen = {stage: {"checks": {}, "counts": {}} for stage in STAGES}
    seen["brief"]["checks"] = {name: checks[name] for name in ("brief", "option", "graph", "reaches") if name in checks}
    told = result.get("rejection")
    if told is not None:  # the case has an option that looks like the answer: who says what it misses?
        full = any(row.get("coverage") == "full" for row in result.get("options") or [])
        seen["brief"]["checks"]["brief_reason"] = bool(told.get("brief")) and not full
        if result.get("plan"):
            seen["plan"]["checks"]["plan_reason"] = bool(told.get("plan"))
    calls = [row for row in attempts(result) if row.get("status") not in ("reserved", "interrupted")]
    drafts = [row for row in calls if row["skill"] == "shogun" and row.get("action") == "draft"]
    if drafts:
        seen["plan"]["counts"]["plan_revisions"] = len(drafts)-1
    # The hidden checks read the project of every run. Before Niten works on it, they say nothing about its result.
    if any(row["skill"] == "niten" for row in calls) or result.get("changed"):
        seen["final tree"]["checks"] = {name: checks[name] for name in ("production", "staging", "import", "unchanged")
                                        if name in checks}
        if "scope" in checks:
            seen["final tree"]["counts"]["scope"] = len(result["checks"]["scope"])
    if case_of(result) in DELIVERY:
        if judgment(result) != "none":
            seen["verdict"]["checks"]["kagami_accepts"] = judgment(result) == "accepted"
        first = (result.get("retro") or {}).get("first_pass")
        if first is not None:  # also when the last reply of Kagami judged nothing
            seen["verdict"]["counts"]["first_pass"] = int(first)
    return seen


def states(result):
    """Each stage as `pass`, `fail` or `unknown`, which is never a pass."""
    return {stage: "unknown" if not row["checks"] else "pass" if all(row["checks"].values()) else "fail"
            for stage, row in stages(result).items()}


def difference(base, candidate):
    """The first stage in which the results of two arms show something else, and who does better there. It is what was
    observed and no cause. A stage that only one arm shows is no difference, and it is named apart."""
    views = {side: [stages(result) for result in arm] for side, arm in (("baseline", base), ("candidate", candidate))}
    first, alone = None, {}
    for stage in STAGES:
        seen, ahead = [], set()
        for kind in ("checks", "counts"):
            for name in dict.fromkeys(name for arm in views.values() for view in arm for name in view[stage][kind]):
                was, now = ([view[stage][kind][name] for view in arm if name in view[stage][kind]]
                            for arm in views.values())
                # The two rates, without a division. It is 0 when only one arm has the check.
                step = sum(now)*len(was)-sum(was)*len(now)
                if step:
                    seen.append({"name": name, "kind": kind, "baseline": was, "candidate": now})
                    if kind == "checks" and stage != "verdict":  # to accept more results is not to be better
                        ahead.add("candidate" if step > 0 else "baseline")
        if seen and not first:
            first = {"stage": stage, "seen": seen, "ahead": ahead.pop() if len(ahead) == 1 else None}
        shown = [side for side, arm in views.items()
                 if any(view[stage]["checks"] or view[stage]["counts"] for view in arm)]
        if len(shown) == 1:
            alone[stage] = shown[0]
    return {"first": first, "alone": alone}


def group(base, candidate, leaf, mixed=()):
    """One job of two arms, each its results by trial number: every trial judged, and what the decision needs."""
    rows = {side: [{"trial": n, **judge(trials[n]), "stages": states(trials[n])} for n in sorted(trials)]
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
    found["difference"] = difference(*valid) if all(valid) and not found["unfair"] else None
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


def add(cells):
    """One metric of several calls, skills or results together. The value is null when no part of it is known."""
    known = [cell["value"] for cell in cells if cell["value"] is not None]
    unknown = {}
    for cell in cells:
        for text, count in cell.get("unknown", {}).items():
            unknown[text] = unknown.get(text, 0)+count
    return {"value": sum(known) if known or not cells else None, "unknown": unknown,
            **{key: sum(cell.get(key, 0) for cell in cells) for key in ("measured", "calls")}}


def complete(cell):
    return cell["value"] is not None and cell["measured"] == cell["calls"] and not cell["unknown"]


def spend(result):
    """What one result spent, by metric: the known `value`, how many of its `calls` reported it (`measured`) and what is
    `unknown`. Units are what Hakke reserved, and no call reports them."""
    retro = result.get("retro") or {}
    skills = {row["skill"]: row for row in retro.get("skills") or []}
    lost = {} if retro else {"results without a retrospective": 1}
    blind = result.get("charged_unknown") or result.get("charged") is None  # then `charged` is the whole limit
    # The wall time ends at the last saved step, so it does not hold a call that never came back.
    cut = {"results with an unfinished call": 1} if retro.get("outcome") == "unfinished_call" else {}
    found = {"units": add([{"value": None, "unknown": {"results whose account could not be read": 1}} if blind
                           else {"value": result["charged"]}]),
             "wall_s": add([{"value": (retro.get("time") or {}).get("wall_seconds"), "unknown": lost or cut}])}
    for name in ("claude", "codex"):
        for metric, key in (("in", "input_tokens"), ("out", "output_tokens")):
            cells = [{"value": None, "unknown": lost}] if lost else []
            for skill in ("shinobi", "shogun", "niten", "kagami"):
                mine = [row for row in attempts(result) if row["skill"] == skill and client(row) == name]
                told = skills.get(skill, {}).get(name) or {"calls": 0, key: {"value": None, "measured": 0}}
                # The statistics of Shogun and Niten count the calls that they finished. One that Hakke reserved and
                # that never came back is a call too, and it reported nothing.
                never = sum(row.get("status") in ("reserved", "interrupted") for row in mine)
                calls = max(len(mine), told["calls"]+(never if "unread_plans" in told else 0))
                unread = told.get("unread_plans") or 0
                if calls or unread:
                    cells.append({**told[key], "calls": calls,
                                  "unknown": {"plan statistics that could not be read": unread} if unread else {}})
            found[f"{name}_{metric}"] = add(cells)
    found["usd"] = add([{"value": None, "unknown": lost}] if lost else
                       [{**row["usd"], "calls": row["calls"]} for row in skills.values()])
    return found


def values(rows, leaf):
    """What the results of one arm asked for the leaf, and whether they have more than one value of it."""
    asked = sorted({value for value in (settings(row)[leaf] for row in rows) if value})
    return asked, len(asked) > 1 or len(set().union(*(supplied(row, leaf) for row in rows))) > 1


def costs(base, candidate, jobs, leaf="revisions.kurama"):
    """The spend of every result for each credited one, by job and by kind of job. A failed result counts, and so does
    an invalid one that reserved units. An arm without a credited result has no figure. Two arms are compared on a
    metric only when it is complete in both, and only when they are a pair and ran the same trials. A crash is no
    evidence for the decision, but its units are in the spend, so its settings count here."""
    kinds = {job: next(iter({**base.get(job, {}), **candidate.get(job, {})}.values())) for job in jobs}
    delivery = [job for job in jobs if case_of(kinds[job]) in DELIVERY]
    other = [job for job in jobs if job not in delivery]
    rows = []
    for scope, held in (*((job, [job]) for job in jobs), ("all deliveries", delivery),
                        ("all research and checkpoint jobs", other)):
        if not held:
            continue
        ran, row = {}, {"scope": scope, "jobs": held,
                        "per": "verified solve" if held[0] in delivery else "solved result"}
        for side, arm in (("baseline", base), ("candidate", candidate)):
            ran[side] = {(job, n): result for job in held for n, result in arm.get(job, {}).items()
                         if judge(result)["class"] != "invalid" or result.get("charged") != 0}
            credited = sum(judge(result)["class"] in CREDITED for result in ran[side].values())
            spent = [spend(result) for result in ran[side].values()]
            total = {metric: add([one[metric] for one in spent]) for metric in METRICS}
            for cell in total.values():
                cell["each"] = cell["value"]/credited if credited and cell["value"] is not None else None
            row[side] = {"results": len(spent), "credited": credited, "spent": total}
        odd = any(values(arm.values(), leaf)[1] for arm in ran.values()) or any(
            unfair(old, new, leaf) for (job, _), old in ran["baseline"].items()
            for (same, _), new in ran["candidate"].items() if job == same)
        row["why"] = [text for wrong, text in (
            (any(job["unfair"] for job in jobs.values()), "the arms are not a pair"),
            (odd, "a result in the spend has other or unknown settings"),
            (set(ran["baseline"]) != set(ran["candidate"]), "the arms did not run the same trials")) if wrong]
        row["compared"] = [metric for metric in METRICS if not row["why"] and all(
            row[side]["credited"] and complete(row[side]["spent"][metric]) for side in ran)]
        rows.append(row)
    return rows


def arms(base, candidate, leaf="revisions.kurama"):
    """Two arms, each its results by job and trial: the values of the declared leaf, every job, the decision and the
    spend. A leaf with two values in one arm is no factor, so no job of it is a pair."""
    held, mixed = {}, []
    for side, rows in (("baseline", base), ("candidate", candidate)):
        # An invalid trial is no evidence here either, also when it holds a profile that Kurama refused.
        ran = [row for trials in rows.values() for row in trials.values() if judge(row)["class"] != "invalid"]
        held[side], several = values(ran, leaf)
        if several:
            mixed.append(f"{leaf} has more than one value in the {side}")
    jobs = {job: group(base.get(job, {}), candidate.get(job, {}), leaf, mixed) for job in sorted({*base, *candidate})}
    return {"vary": {"leaf": leaf, **held}, "jobs": jobs, "decision": decide(jobs),
            "spend": costs(base, candidate, jobs, leaf)}
