"""What a run did, read from what Hakke keeps: the saved steps, the calls, their receipts and the command log. No model
call."""
from datetime import datetime, timezone
import json

from .engine import budget, spent
from .store import read

SKILLS = ("shinobi", "shogun", "niten", "kagami")
TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")
CONFIGURED = ("model", "effort", "reviewer", "reviewer_effort")
OPERATOR = ("user approved", "scope changed", "operator requested retry", "operator acknowledged an interrupted call",
            "user extended budget", "new acceptance check")
BETWEEN = ("user extended budget", "memory checks current")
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


def clock(stamp):
    return int(datetime.fromisoformat(stamp).timestamp())


def commands(folder):
    """The commands in RUN_DIR/commands.jsonl, in order. None is a run without a log. A line that is broken, or an end
    without its start, shows another command: the one before it is not `sure` and the one after it not `clean`."""
    rows, clean = {}, True
    try:
        lines = (folder/"commands.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    for line in lines:
        try:
            row = json.loads(line)
            key, event, time, phase = str(row["id"]), row["event"], clock(row["time"]), str(row["phase"])
        except (ValueError, KeyError, TypeError):
            key = event = None
        if event == "start":
            rows[key] = {"start": time, "end": None, "phase": None, "clean": clean, "sure": True}
            clean = True
        elif event == "end" and key in rows:
            rows[key].update(end=time, phase=phase)
        else:
            if rows:
                list(rows.values())[-1]["sure"] = False
            clean = event == "end"
            if clean:  # only its end is known
                rows[key] = {"start": time, "end": time, "phase": phase, "clean": False, "sure": False}
    return list(rows.values()) or None


def split(events, rows, log):
    """Cut the wall time into parts that add up to it: calls, Hakke's own work, no command, and what nobody can tell. A
    call that one command reserved and another recovered counts inside these two only, also in its `seconds`, which are
    null when one of them is not known. Every doubt goes to `unattributed`."""
    first, last, log = clock(events[0][0]), clock(events[-1][0]), log or []
    steps = [clock(event[0]) for event in events]
    ends = {i: (clock(row["started"]), clock(row["ended"])) for i, row in enumerate(rows) if row["ended"]}
    spans = []
    for n, row in enumerate(log):
        # A command without an end was alive at its last saved step or receipt. After that nobody knows.
        limit = log[n+1]["start"] if n+1 < len(log) else last+1
        alive = [time for time in (*steps, *(end for _, end in ends.values())) if row["start"] <= time < limit]
        whole = row["end"] is not None and row["end"] >= row["start"]
        alive = alive if row["sure"] else []
        spans.append((row["start"], row["end"] if whole else max(alive, default=row["start"]), whole))
    home = lambda time: max((n for n, (start, until, _) in enumerate(spans) if start <= time <= until), default=None)
    vague = []  # from the reservation of a call without a known end to the next saved step of its command
    marks = [n for n, event in enumerate(events) if event[2].startswith("reserved ")]
    for i, (mark, row) in enumerate(zip(marks, rows)):
        if i not in ends:
            start, n = clock(row["started"]), home(clock(row["started"]))
            until = steps[mark+1] if mark+1 < len(steps) else last
            vague.append((start, until if n is None else min(until, spans[n][1])))
    pieces = []
    for i, (start, end) in ends.items():
        n, m = home(start), home(end)
        if end <= spans[n][1] if n is not None else not any(start < span[0] <= end for span in spans):
            pieces.append((start, end))
            continue
        met = [(start, spans[n][1])] if n is not None else []
        met += [(spans[m][0], end)] if m is not None else []
        rows[i]["seconds"] = sum(b-a for a, b in met) if len(met) == 2 and spans[n][2] and log[m]["sure"] else None
        pieces += met
    calls, hakke, idle, rest = 0, 0, {}, 0
    points = {first, last, *(time for span in (*spans, *pieces, *vague) for time in span[:2])}
    points = sorted(time for time in points if first <= time <= last)
    for a, b in zip(points, points[1:]):
        within = lambda pairs: [pair for pair in pairs if pair[0] <= a and b <= pair[1]]
        live, busy, lost = within(spans), within(pieces), within(vague)
        before = max((n for n, span in enumerate(spans) if span[1] <= a), default=None)
        after = min((n for n, span in enumerate(spans) if span[0] >= b), default=None)
        start = first if before is None else spans[before][1]
        stop = last if after is None else spans[after][0]
        if live:
            certain = len(live) == 1 and len(busy) < 2 and not lost
            if certain and busy:
                calls += b-a
            elif certain:
                hakke += b-a
            else:
                rest += b-a
        elif before is not None and not spans[before][2]:
            rest += b-a  # the tail of a command without an end
        elif (None not in (before, after) and after == before+1 and log[after]["clean"]
              and not any(start < time < stop for time in steps)):
            idle[log[before]["phase"]] = idle.get(log[before]["phase"], 0)+b-a
        elif len(busy) == 1 and not lost:
            calls += b-a  # a stretch without lines, as in a run of 1.5.1
        else:
            rest += b-a
    known = lambda value: value if value or not rest else None  # nothing found beside a doubt is unknown, not zero
    return {"calls": known(calls) if rows else 0, "hakke": known(hakke) if log else None,
            "idle": known(idle) if log else None, "unattributed": rest}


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
            # the step that recorded the call is not that time, as in a run folder that was copied. These two steps
            # can come between a lost call and its recovery.
            done = next((event[0] for event in steps if event[2] not in BETWEEN), events[-1][0])
            stamp = datetime.fromtimestamp(int(receipt.stat().st_mtime), timezone.utc).isoformat(timespec="seconds")
            if stamp <= done:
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
    rows, log = attempts(s, folder, paid["attempts"]), commands(folder)
    parts = split(s["events"], rows, log)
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
            # `idle` shows that no command ran. It does not show that a person was working.
            "time": {"wall_seconds": between(events[0][0], events[-1][0]),
                     "call_seconds": group(rows, ("seconds",))["seconds"], "parts": parts,
                     "commands": log and {"count": len(log), "without_end": sum(row["end"] is None for row in log)}},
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
    part, ran = data["time"]["parts"], data["time"]["commands"]
    part = {name: "?" if value is None else span(sum(value.values()) if name == "idle" else value)
            for name, value in part.items()}
    phases = ", ".join(f"{name} {span(value)}" for name, value in (data["time"]["parts"]["idle"] or {}).items())
    lines = [f"Run {data['id']}: {data['outcome']}. Verdict: {data['verdict'] or 'none'}. First pass: {first}.",
             f"Time: wall {span(data['time']['wall_seconds'])}, in calls {timed(rows)}.",
             f"Split: calls {part['calls']}, Hakke {part['hakke']}, idle {part['idle']}"
             f"{' ('+phases+')' if phases else ''}, unattributed {part['unattributed']}. Commands: "
             + (f"{ran['count']}, {ran['without_end']} without an end." if ran else "?."),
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
