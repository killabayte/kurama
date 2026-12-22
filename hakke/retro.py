"""What a run did, read from what Hakke already keeps: the saved steps, the calls and their receipts. No model call."""
from datetime import datetime, timezone
import json

from .engine import budget, spent
from .store import read

SKILLS = ("shinobi", "shogun", "niten", "kagami")
TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")
CONFIGURED = ("model", "effort", "reviewer", "reviewer_effort")
OPERATOR = ("user approved", "scope changed", "operator requested retry", "operator acknowledged an interrupted call",
            "user extended budget", "new acceptance check")
COUNTS = {"repairs": ("IMPLEMENTATION_DEFECT",), "replans": ("PLAN_DEFECT",), "research_returns": ("RESEARCH_GAP",),
          "revisions": ("Shogun revision", "Niten revision"), "pauses": ("paused",),
          "clarifications": OPERATOR[1:2], "retries": OPERATOR[2:4], "extensions": OPERATOR[4:5],
          "rechecks": OPERATOR[5:], "stops": ("user stopped",),
          # A saved decision to research again by itself after Shinobi refused a cited file. Hakke records it
          # before it reserves the call, so a failed preflight can leave one without a call.
          "corrections": ("citation refused",)}


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def between(start, end):
    return max(0, round((datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()))


def group(rows, keys):
    """Sum each counter over the rows that report it, with how many did: the shape of Shogun's and Niten's stats."""
    out = {"calls": len(rows)}
    for key in keys:
        known = [row[key] for row in rows if number(row.get(key))]
        out[key] = {"value": round(sum(known), 3) if known else None, "measured": len(known)}
    return out


def total(groups, unread):
    """Add up the stats that Shogun or Niten gave for each plan. A counter that none of them measured stays unknown."""
    out = {"calls": sum(g["calls"] for g in groups), "unread_plans": unread}
    for key in TOKENS:
        known = [g[key] for g in groups if g.get(key, {}).get("measured")]
        out[key] = {"value": sum(c["value"] for c in known) if known else None,
                    "measured": sum(c["measured"] for c in known)}
    return out


def asked(folder):
    """The graph questions of each research call, from the lines that the tool wrote. No line is no question.
    Answered means rows or a path, not a name that the graph does not know or cannot tell apart."""
    out = {}
    try:
        for line in (folder/"graph.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            cell = out.setdefault(row["call"], {"questions": 0, "answered": 0})
            cell["questions"] += 1
            cell["answered"] += row["status"] in ("ok", "no path")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return out


def attempts(s, folder, rows):
    """One row per reserved call. A replayed receipt stays one row, and a retry is a row of its own."""
    out, events, questions = [], s["events"], asked(folder)
    marks = [n for n, event in enumerate(events) if event[2].startswith("reserved ")]+[len(events)]  # one per call
    for i, call in enumerate(rows):
        skill, _, action = call["role"].partition(".")
        steps = events[marks[i]+1:marks[i+1]] if i+1 < len(marks) else []  # saved after this call, before the next
        row = {"attempt": i, "skill": skill, "action": action or None, "units": call["units"],
               "status": call["status"], "started": call["started"], "ended": None, "seconds": None}
        receipt = folder/f"call-{i}.json"
        have = call["status"] != "reserved" and receipt.is_file()  # a call that no step has recorded has no end yet
        if have:
            # Hakke writes the receipt when the call returns: its file time is the end of the call. A file time after
            # the last saved step is not that time, as in a run folder that was copied.
            stamp = datetime.fromtimestamp(int(receipt.stat().st_mtime), timezone.utc).isoformat(timespec="seconds")
            if stamp <= events[-1][0]:
                row.update(ended=stamp, seconds=between(row["started"], stamp))
        if call["role"] in ("shinobi", "niten.work"):  # the two Claude turns that Hakke starts itself
            use = call["claude_usage"] if isinstance(call.get("claude_usage"), dict) else {}
            # Claude Code counts cached input apart. The family counts it inside the input, as Codex does.
            parts = [use.get(k) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")]
            row.update(client="claude", input_tokens=sum(parts) if all(map(number, parts)) else None,
                       cached_input_tokens=use.get("cache_read_input_tokens"),
                       output_tokens=use.get("output_tokens"), usd=call.get("reported_usd"),
                       reported_models=call.get("reported_models"))
            if call["role"] == "shinobi":
                # Null: the call had no graph tool, or its receipt does not say. Else what the tool recorded.
                row["graph"] = questions.get(i, {"questions": 0, "answered": 0}) if call.get("graph") else None
        elif skill == "kagami":
            data = read(receipt) if have else {}
            turns = data.get("usage") if isinstance(data.get("usage"), list) else []
            checks = data.get("checks") if isinstance(data.get("checks"), list) else None
            # `verdict` is what Kagami said. `accepted` is what Hakke did with it: only this step accepts a result.
            row.update(client="codex", verdict=data.get("verdict"),
                       accepted=any(step[2] == "independently verified" for step in steps),
                       model=data.get("model"), effort=data.get("effort"),
                       criteria=len(data["criteria"]) if isinstance(data.get("criteria"), list) else None,
                       checked=None if checks is None else len(checks),
                       passed=None if checks is None else sum(c.get("verdict") == "PASS" for c in checks),
                       other=len(data["other"]) if isinstance(data.get("other"), list) else None,
                       result_sha256=data.get("result_sha256"),
                       **{k: sum(t[k] for t in turns) if turns and all(isinstance(t, dict) and number(t.get(k))
                                                                         for t in turns) else None for k in TOKENS})
        out.append(row)
    return out


def retro(s, folder):
    paid = budget(s, folder)
    rows = attempts(s, folder, paid["attempts"])
    visits = []
    for row in rows:  # A visit: calls to one skill with no other skill between them.
        if not visits or visits[-1]["skill"] != row["skill"]:
            visits.append({"visit": len(visits)+1, "skill": row["skill"], "attempts": []})
        visits[-1]["attempts"].append(row["attempt"])
        row["visit"] = len(visits)
    events = s["events"]
    notes = [event[2] for event in events]
    counts = {name: sum(note in words for note in notes) for name, words in COUNTS.items()}
    counts["approvals"] = sum(note.startswith(OPERATOR[0]) for note in notes)
    plans = {name: [u[name] for u in paid["upstream"] if isinstance(u.get(name), dict)] for name in ("shogun", "niten")}
    unread = {name: sum(u.get(name) == "unavailable" for u in paid["upstream"]) for name in plans}
    own = lambda skill, client: group([r for r in rows if r["skill"] == skill and r.get("client") == client], TOKENS)
    shogun = lambda *names: total([g[k] for g in plans["shogun"] for k in names if k in g], unread["shogun"])
    tokens = {"shinobi": {"claude": own("shinobi", "claude")},
              "shogun": {"claude": shogun("drafts"), "codex": shogun("reviews", "consults")},
              "niten": {"claude": own("niten", "claude"),
                        "codex": total([g["total"] for g in plans["niten"]], unread["niten"])},
              "kagami": {"codex": own("kagami", "codex")}}
    skills = []
    for name in SKILLS:
        mine = [r for r in rows if r["skill"] == name]
        if mine:
            skills.append({"skill": name, "visits": len({r["visit"] for r in mine}),
                           "units": sum(r["units"] for r in mine), **group(mine, ("seconds", "usd")), **tokens[name]})
    checks = [r for r in rows if r["skill"] == "kagami" and r["status"] == "recorded"]  # a saved step used the reply
    judged = [r for r in checks if r["verdict"] != "BLOCKED"]  # a blocked check does not count for the first pass
    first = judged[0] if judged else {}
    last = checks[-1] if checks else {}
    accepted = s["phase"] == "done" and s.get("verdict") == "PASS"
    return {"schema": "kurama.retro.v1", "id": s["id"], "created": s["created"], "updated": s["updated"],
            "outcome": ("accepted" if accepted else "unfinished_call" if s["pending"] is not None
                        else s["phase"] if s["phase"] in ("awaiting_approval", "needs_input", "stopped")
                        else "incomplete"),
            # The current brief names an option that needs no change. It says nothing about why a run stopped.
            "reuse_offered": bool(s.get("reuse")),
            "last_phase": s["phase"], "verdict": s.get("verdict"), "accepted": accepted,
            # Unknown when no check counts, or when the first one has no receipt and no acceptance.
            "first_pass": first["accepted"] if first.get("accepted") or first.get("verdict") else None,
            "acceptance": {"checks": len(checks), "verdicts": [r["verdict"] for r in checks],
                           **{k: last.get(k) for k in ("criteria", "checked", "passed", "other", "result_sha256")}},
            # The saved steps do not say when a command starts or stops, so the rest of the wall time stays unsplit:
            # Hakke's own work, the operator's time and stops.
            "time": {"wall_seconds": between(events[0][0], events[-1][0]),
                     "call_seconds": group(rows, ("seconds",))["seconds"]},
            "visits": visits, "hops": max(0, len(visits)-1), "units": spent(s), "counts": counts,
            "skills": skills, "attempts": rows,
            "models": {name: {k: v for k, v in s["models"][name].items() if k in CONFIGURED} for name in SKILLS}}


def render(data):
    """The same retrospective as plain lines: a timeline of the visits and a table of the skills. `?` is unknown."""
    def span(seconds):
        return f"{seconds//60}m {seconds%60:02d}s" if seconds >= 60 else f"{seconds}s"
    def shown(cell, calls, form):
        if not cell["measured"]:
            return "?"
        return form(cell["value"])+(f" ({cell['measured']} of {calls})" if cell["measured"] < calls else "")
    def timed(rows):
        return shown(group(rows, ("seconds",))["seconds"], len(rows), span)
    def tokens(cell):
        if not cell:
            return "-"  # this skill has no turn of that client
        return ("/".join(shown(cell[k], cell["calls"], lambda value: f"{round(value):,}") for k in TOKENS)
                + (f" (stats of {cell['unread_plans']} plans not read)" if cell.get("unread_plans") else ""))
    def grid(table):
        width = [max(len(line[i]) for line in table) for i in range(len(table[0]))]
        return ["  ".join(cell.ljust(size) for cell, size in zip(line, width)).rstrip() for line in table]
    check, rows = data["acceptance"], data["attempts"]
    known = lambda value: "?" if value is None else value
    steps = ", ".join(f"{name.replace('_', ' ')} {count}" for name, count in data["counts"].items() if count)
    first = {True: "yes", False: "no"}.get(data["first_pass"], "unknown" if check["checks"] else "no check")
    lines = [f"Run {data['id']}: {data['outcome']}. Verdict: {data['verdict'] or 'none'}. First pass: {first}.",
             f"Time: wall {span(data['time']['wall_seconds'])}, in calls {timed(rows)}.",
             f"Path: visits {len(data['visits'])}, hops {data['hops']}, calls {len(rows)}, units {data['units']}. "
             f"Steps: {steps or 'none'}.",
             f"Kagami checks: {', '.join(map(str, map(known, check['verdicts'])))}. Last check: criteria "
             f"{known(check['criteria'])}, passed {known(check['passed'])} of {known(check['checked'])}, "
             f"other defects {known(check['other'])}." if check["checks"] else "Kagami checks: none."]
    graphs = [row["graph"] for row in rows if row.get("graph")]
    if graphs:
        lines.append(f"Graph: {sum(g['questions'] for g in graphs)} questions, "
                     f"{sum(g['answered'] for g in graphs)} answered, in {len(graphs)} research calls with the tool.")
    if data["reuse_offered"]:
        lines.append("The brief names an existing option that needs no change.")
    lines.append("")
    timeline = [["visit", "skill", "started", "calls", "units", "time", "result"]]
    for visit in data["visits"]:
        mine = [rows[i] for i in visit["attempts"]]
        timeline.append([str(visit["visit"]), visit["skill"], mine[0]["started"], str(len(mine)),
                         str(sum(r["units"] for r in mine)), timed(mine),
                         ", ".join(r.get("verdict") or r["status"] for r in mine
                                   if r.get("verdict") or r["status"] != "recorded")])
    table = [["skill", "visits", "calls", "units", "time", "claude in/cached/out", "codex in/cached/out", "usd"]]
    for row in data["skills"]:
        table.append([row["skill"], str(row["visits"]), str(row["calls"]), str(row["units"]),
                      shown(row["seconds"], row["calls"], span), tokens(row.get("claude")),
                      tokens(row.get("codex")), shown(row["usd"], row["calls"], lambda v: f"{v:.2f}")])
    return "\n".join(lines+grid(timeline)+[""]+grid(table))
