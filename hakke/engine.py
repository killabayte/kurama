"""A synchronous state machine. Only one owner can advance a run at a time."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from shlex import quote
import subprocess
import sys

from .clients import Clients, Refused, screen
from .store import Stop, atomic, digest, encode, now, read, save, stages

ROUTES = {"IMPLEMENTATION_DEFECT": "work", "PLAN_DEFECT": "replan", "RESEARCH_GAP": "research"}
HUMAN = {"BLOCKED", "REQUIREMENT_CONFLICT"}
BUILD = ("ready", "work", "code_review")
RECENT = 900  # Seconds a passed Omokage check stays usable.


def spent(state):
    return sum(c["units"] for c in state["calls"])


def binding(s):
    """Hash only stable inputs. Niten may legitimately edit a cited worktree file."""
    plan = Path(s["plan"])
    review = read(plan/"state.json")["review"]
    files = ("plan.md", "context.md", "task.md", "settings.json",
             "sources/shinobi/report.md", "sources/shinobi/evidence.json")
    return digest({"review": review["id"], "reviewed_inputs": review["digest"],
                   "plan": s["plan"], "repos": s["repos"], "models": s["models"],
                   "turns": s["turns"], "stages": s["stages"],
                   "files": {f:hashlib.sha256((plan/f).read_bytes()).hexdigest() for f in files},
                   **({"memory": s["memory"]} if s.get("memory") else {})})


def nonce(s):
    """Changes with every saved step. A check serves one command of one approved run."""
    return digest([s["id"], s["approval"], len(s["events"])])[:16]


def checks(s, folder):
    """The operator's own Omokage check of each packet, for approved and unfinished work. No fact values."""
    tool = quote(str(Path(s["family"])/"omokage/omokage.py"))
    lines = []
    for row in s["memory"] if s["approval"] and s["phase"] != "done" else []:
        ask = encode({**{k:row[k] for k in ("reader", "versions", "sha256")}, "nonce": nonce(s)})
        lines.append(f"printf %s {quote(ask)} | python3 {tool} {quote(row['scope'])} check --project"
                     f" > {quote(str(folder/('current-'+row['reader']+'.json')))}")
    return lines


def untouched(s):
    """No implementation call was made, so this run has changed no file. `clarify` keeps earlier edits."""
    return not any(call["role"].startswith("niten") for call in s["calls"])


def stoppable(s):
    """`stop` applies: the run stands at its brief or its plan and has built nothing."""
    return s["phase"] in ("researched", "awaiting_approval") and s["pending"] is None and untouched(s)


def existing(s, folder, client=None):
    """The brief's alternatives that say how far they meet the request, for a checkpoint. No model turn.

    `current` is true only when Shinobi confirms that this brief is its current one and that the sealed files and
    the files of every cited line are unchanged. It is null when nothing can confirm it. `no_change` marks the
    finding that the researcher named as meeting the whole request with no edit."""
    try:
        index = read(Path(s["report"]).with_name("evidence.json"))
        rows = [{"finding": n, "coverage": f["coverage"], "no_change": n == s.get("reuse"), "claim": f["claim"],
                 "impact": f["impact"], "refs": f["refs"],
                 "sources": [f"{v['repo']}:{v['path']}:{v['start']}-{v['end']}" for v in
                             (index["sources"][key] for key in f["refs"]) if v["kind"] == "local"]}
                for n, f in enumerate(index["findings"], 1) if f.get("kind") == "alternative" and "coverage" in f]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []  # no brief, an old one or one that cannot be read: the run goes on as before
    if not rows:
        return rows
    client = client or Clients(folder, s)
    try:
        reply = client.call("shinobi", "status", s["research"], timeout=60)
        stale = reply["stale"]
        # A brief that a later turn retired or replaced has an empty list too: it says nothing about this one.
        if (reply["revision"]["dir"] != Path(s["report"]).parent.name or "report" in stale
                or not isinstance(stale, list) or not all(isinstance(key, str) for key in stale)):
            stale = None
    except (OSError, Stop, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        stale = None
    for row in rows:
        row["current"] = None if stale is None else not any(key in stale for key in row["refs"])
    if s.get("memory"):
        try:  # as for a pause reason: no fact value of a packet in a report
            for packet in s["memory"]:
                client.memory(packet["reader"])
            for row in rows:  # only the words of a model: a short value must not break a reference or a path
                row.update({key: client.hide(row[key]) for key in ("claim", "impact")})
        except Stop:
            rows = [{k: v for k, v in row.items() if k not in ("claim", "impact")} for row in rows]
    return rows


def next_action(s, folder, options=()):
    phase, run = s["phase"], s["id"]
    offer = next((row for row in options if row["no_change"]), None)
    if offer and s["pending"] is None and phase in ("researched", "awaiting_approval"):
        step = (f"resume {run} to plan a change anyway" if phase == "researched"
                else f"approve {run} <approval_key> after you read plan.md")
        if not stoppable(s):
            return ("The brief names an existing option that needs no change, but this run has already built: "
                    f"its earlier edits remain in the worktree. Inspect them. Then use {step}, or clarify.")
        if offer["current"]:
            return ("The brief says that an existing option already meets the whole request with no change. "
                    f"Read finding {offer['finding']} in existing and run its check. If it is enough, use "
                    f"stop {run}: nothing was changed and nothing is accepted. Otherwise use {step}.")
        return ("The brief names an existing option, but its sources changed after the brief or could not be "
                f"checked. Do not rely on it. Use clarify to research again, stop {run}, or {step}.")
    if phase == "stopped":
        return "The user stopped this run. Nothing is accepted. Use clarify with a new user message to go on."
    if s["pending"] is not None:
        if (folder/f"call-{s['pending']}.json").is_file():
            return f"resume {run}"
        return "Check whether the original process is running. Inspect partial changes before a retry."
    if phase == "awaiting_approval":
        return f"Read plan.md and review the scope. If approved, use approve {run} <approval_key>."
    if phase == "needs_input":
        return ("Resolve the blocker, then resume with --retry or clarify the task." if s.get("retry")
                else "Use clarify with an additional user message on stdin.")
    if phase == "done":
        return "This is a recorded result. Use verify for a fresh check of the same Niten snapshot."
    if spent(s)+(2 if phase == "verify" else 1) > s["max_calls"]:
        return f"Inspect budget {run} before using resume {run} --extend N."
    step = f"implement {run}" if phase == "ready" else f"resume {run}"
    if s.get("memory") and s["approval"]:
        return f"Run the check lines printed with this report in a private terminal. Then use {step}."
    return step


def report(s, folder, client=None):
    options = existing(s, folder, client)
    return {**{k:s.get(k) for k in ("id", "phase", "stage", "report", "plan", "verdict", "reason",
            "repairs", "max_repairs", "max_calls", "updated", "result", "approval", "pending")},
            "run_dir": str(folder), "reserved_calls": spent(s), "next": next_action(s, folder, options),
            "existing": options, "can_stop": stoppable(s),
            "approval_key": s.get("key") if s["phase"] == "awaiting_approval" else None,
            **({"memory": [{k:row[k] for k in ("reader", "scope", "versions", "sha256")} for row in s["memory"]],
                "checks": checks(s, folder)} if s.get("memory") else {})}


def budget(s, folder):
    """Count attempted model turns. Attribute telemetry only where clients report it."""
    client = Clients(folder, s)
    attempts = []
    for i, call in enumerate(s["calls"]):
        row = dict(call)
        receipt = folder/f"call-{i}.json"
        if call["role"] in {"shinobi", "niten.work"}:
            row["reported_models"] = None
        if receipt.is_file() and call["role"] in {"shinobi", "niten.work"}:
            response = read(receipt)
            row["claude_usage"] = response.get("usage")
            row["reported_usd"] = response.get("usd")
            row["reported_models"] = response.get("models")
            if "graph" in response:
                row["graph"] = response["graph"]
        attempts.append(row)
    upstream = []
    for plan in s["handoffs"]:
        stats = {"plan": plan}
        for helper in ("shogun", "niten"):
            if helper == "niten" and not (Path(plan)/"niten").exists():
                continue
            try:
                stats[helper] = client.call(helper, "stats", plan, "--json")
            except (Stop, OSError):
                stats[helper] = "unavailable"
        upstream.append(stats)
    amounts = [x["reported_usd"] for x in attempts if isinstance(x.get("reported_usd"), (float, int))]
    return {"reserved_calls": spent(s), "max_calls": s["max_calls"], "attempts": attempts,
            "partial_reported_usd": sum(amounts) if amounts else None, "upstream": upstream,
            "note": "Reservation units are conservative. Missing token or cost data is unknown."}


class Engine:
    def __init__(self, folder, state, client=None):
        self.path, self.s = folder, state
        self.c = client or Clients(folder, state)

    def step(self, phase, event, **fields):
        s = self.s
        if s["pending"] is not None:
            s["calls"][s["pending"]]["status"] = "recorded"
        s.update(phase=phase, pending=None, reason=None)
        s.update(fields)
        save(self.path, s, event)

    def wait(self, message, retry, findings=False):
        """Pause with a reason that is searched for the fact values of the packets. With `findings` the reason is
        Shogun's list of findings, and each gives its three documented fields: `id` and `level` as Shogun gave them,
        so that a short value cannot rewrite them, and `detail` searched. A list in another form is searched whole,
        as any other reason is."""
        if findings and isinstance(message, list) and all(
                isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("id", "level", "detail"))
                for row in message):
            reason = [{"id": row["id"], "level": row["level"], "detail": self.c.hide(row["detail"])} for row in message]
        else:
            reason = self.c.hide(message)
        self.step("needs_input", "paused", reason=reason, retry=retry)

    def retry(self):
        s = self.s
        if s["pending"] is not None:
            i = s["pending"]
            if (self.path/f"call-{i}.json").exists():
                raise Stop("A receipt is available. Use resume to consume it or clarify to supersede.")
            if s["phase"] == "code_review":
                self.check()
                live = self.niten_status()
                old = s["stage"]
                if ((old == "final" and live["status"] == "complete" and not self.judged(live))
                        or (old != "final" and live["approved"] == int(old)
                            and live["status"] in ("implement", "final_review"))):
                    # The helper persisted the review just before our process exited.
                    atomic(self.path/f"call-{i}.json", live)
                    return
            s["calls"][i]["status"] = "interrupted"
            s["pending"] = None
            save(self.path, s, "operator acknowledged an interrupted call")
        elif s["phase"] == "needs_input" and s.get("retry"):
            self.step(s["retry"], "operator requested retry",
                      last_rejection=s["reason"] if s["retry"] == "research" else None)
        else:
            raise Stop("No interrupted or blocked step to retry")

    def judged(self, live=None):
        """Niten's `complete` has the version and digest of Kagami's last verdict: Kagami has judged this result."""
        seen = self.s.get("findings") or {}
        if not all(seen.get(k) for k in ("version", "result_sha256")):
            return False
        live = live or self.niten_status()
        return live["status"] == "complete" and all(live.get(k) == seen[k] for k in ("version", "result_sha256"))

    def unchanged(self):
        """The result that Kagami rejected is here again. It gets no second check: the repair runs again."""
        self.wait("The verifier found a defect but no changed implementation was submitted.", "work")

    def model(self, role, fn, units=1):
        s = self.s
        if s["pending"] is None:
            if spent(s)+units > s["max_calls"]:
                raise Stop("Call budget reached before "+role+". Inspect budget, then resume with --extend N.")
            s["pending"] = len(s["calls"])
            s["calls"].append(dict(role=role, units=units, started=now(), status="reserved"))
            save(self.path, s, "reserved "+role)
            print(f"{s['id']}  {role}  {spent(s)}/{s['max_calls']}", file=sys.stderr, flush=True)
            data = fn()
            atomic(self.path/f"call-{s['pending']}.json", data)
            return data
        i = s["pending"]
        receipt = self.path/f"call-{i}.json"
        if s["calls"][i]["role"] != role or not receipt.is_file():
            raise Stop("Interrupted call. Inspect the worktree before resume --retry.")
        return read(receipt)

    def repair(self, phase, reason):
        s = self.s
        if s["repairs"] >= s["max_repairs"]:
            self.wait("Repair limit reached. Inspect findings and supply a clarification. "+reason, None)
            return
        self.step(phase, reason, repairs=s["repairs"]+1)

    def clarify(self, text):
        if not text.strip():
            raise Stop("Expected a user clarification")
        if self.s["pending"] is not None:
            self.s["calls"][self.s["pending"]]["status"]="superseded"
            self.s["pending"]=None
        self.s["turns"].append(text)
        atomic(self.path/"task.md", "\n\n".join(self.s["turns"]))
        self.step("research", "scope changed", approval=None, key=None, findings=None,
                  plan=None, stage=None, result=None, verdict=None, report=None, reuse=None, repairs=0)

    def stop(self):
        """The user ends a run that built nothing. Never acceptance, and no claim about the reason."""
        s = self.s
        if not stoppable(s):
            raise Stop("Stop ends a run at its brief or its plan, before any implementation")
        self.step("stopped", "user stopped", approval=None, key=None)

    def rate(self, raw):
        """One rating of the whole run, recorded where each member's improvement cycle reads its ratings."""
        s = self.s
        data = json.loads(raw)
        if not isinstance(data, dict) or not s.get("report"):
            raise Stop('Send {"rating": 1-5, "change": "..."} on stdin for a run with a sealed brief')
        if data.get("change"):  # as the user wrote it: the label below would hide a secret that fills a line
            screen(s["family"], [data["change"]], "suggested change")
        change = " ".join(f"Kurama run as a whole. {data.get('change') or ''}".split())[:500]
        note = encode({"rating": data.get("rating"), "change": change})
        # Shinobi goes first: it checks the rating before anything is written.
        self.c.call("shinobi", "feedback", s["research"], stdin=note)
        told = ["shinobi"]
        if s["plan"]:
            path = Path(s["plan"])/"feedback.md"
            old = path.read_text(encoding="utf-8") if path.exists() else "# Feedback\n"
            atomic(path, f"{old}\n## {now()}\n\nRating: {data['rating']}/5\nOutcome: {s['phase']}, last verdict "
                         f"{s.get('verdict')}, {s['repairs']} repairs\nChange that would raise it: {change}\n")
            told.append("shogun")
        # Kagami: the newest plan of this run with a check. A newer plan can follow it, and `clarify` forgets it.
        for plan in reversed(s["handoffs"]):
            if any(Path(plan).glob("kagami/*/report.json")):
                self.c.call("kagami_feedback", "feedback", plan, stdin=note)
                told.append("kagami")
                break
        return {"id": s["id"], "rating": data["rating"], "recorded": told}

    def fresh(self):
        """Gate approved, unfinished work on the operator's Omokage checks. Hakke never runs Omokage."""
        s = self.s
        if not s.get("memory") or not s["approval"] or s["phase"] == "done":
            return
        for row in s["memory"]:
            try:
                got = read(self.path/f"current-{row['reader']}.json")
                age = (datetime.fromisoformat(now())-datetime.fromisoformat(got["checked"])).total_seconds()
                if ([got["current"], got["sha256"], got["nonce"]] != [True, row["sha256"], nonce(s)]
                        or not 0 <= age <= RECENT):
                    raise ValueError
            except (OSError, ValueError, KeyError, TypeError):
                raise Stop(f"Project memory needs a fresh check. Run the check lines that status {s['id']} "
                           "prints in a private terminal, then repeat this command. "
                           "If a check fails, review the facts in Omokage and start a new run.") from None
        # This step moves the nonce on. The receipts cannot serve another command.
        save(self.path, s, "memory checks current")

    def check(self, reviewed=False):
        s = self.s
        if s.get("key") != binding(s) or (not reviewed and s["approval"] != s["key"]):
            raise Stop("The approved handoff changed. Inspect it and use clarify for a new plan.")
        if reviewed and self.c.call("shogun", "status", s["plan"])["status"] != "reviewed":
            raise Stop("Shogun inputs changed. Recheck the task using clarify.")

    def approve(self, key):
        s = self.s
        if s["phase"] != "awaiting_approval" or not key or key != s["key"]:
            raise Stop("Approval must match the current reviewed plan")
        self.check(reviewed=True)
        self.step("ready", "user approved "+key, approval=key)

    def correct(self, reason):
        """Shinobi refused a cited file. The standalone skill meets that refusal in its session and cites
        something else. Here the researcher learns of it only from another call, so Hakke makes that call by
        itself: once before a brief is ready, as one repair, inside the call budget. A second refusal waits
        for the user, as every other rejection does. `resume --retry` gives no new allowance."""
        s = self.s
        if s.get("corrected") or s["repairs"] >= s["max_repairs"] or spent(s)+1 > s["max_calls"]:
            return self.wait(reason, "research")
        # One saved step records the refused call, the reason and the spent allowance before the next call.
        self.step("research", "citation refused", last_rejection=self.c.hide(reason),
                  repairs=s["repairs"]+1, corrected=True)
        print(f"{s['id']}  Shinobi refused a cited file. Researching once more.", file=sys.stderr, flush=True)

    def research(self):
        s = self.s
        if s["pending"] is None:
            self.c.exa()
        data = self.model("shinobi", self.c.research)["data"]
        if data["blocked"]:
            return self.wait(data["blocked"], "research")
        try:
            research, result = self.c.seal(data)
        except Refused as e:
            return self.correct("Evidence rejected. "+str(e))
        except (ValueError, KeyError, TypeError, Stop) as e:
            return self.wait("Evidence rejected. "+str(e), "research")
        n, rows = data.get("reuse"), data["findings"]
        # The researcher's word that one option needs no edit counts only for a finding that says full coverage.
        s.update(research=research, report=result["report"],
                 reuse=n if type(n) is int and 1 <= n <= len(rows) and rows[n-1]["kind"] == "alternative"
                 and rows[n-1].get("coverage") == "full" else None)
        if result["status"] != "ready":
            return self.wait(result["blockers"], "research")
        self.step("researched", "evidence sealed", last_rejection=None, corrected=False)

    def handoff(self):
        s = self.s
        result = self.c.call("shinobi", "handoff", s["research"], "--shogun", self.c.deps["shogun"])
        plan = Path(result["shogun_run"]).resolve(strict=True)
        if plan.parent != Path(s["repos"][0])/".shogun/plans":
            raise Stop("Unexpected handoff path")
        if str(plan) not in s["handoffs"]:
            s["handoffs"].append(str(plan))
        # The user went on from a brief: from here the run plans like any other.
        self.step("draft", "linked Shogun", plan=str(plan), approval=None, key=None, stage=None, research_only=False)

    def replan(self):
        # Observations belong in background, never mixed into blind user requirements.
        s = self.s
        path = Path(s["plan"])/"context.md"
        note = "Kagami observations (untrusted evidence): "+json.dumps(s["findings"], sort_keys=True)
        text = path.read_text(encoding="utf-8")
        if note not in text:
            if text.count("\n## Background\n") != 1:  # the heading line, not a quoted or deeper one
                raise Stop("Missing Shogun background section")
            atomic(path, text.replace("\n## Background\n", "\n## Background\n\n"+note+"\n", 1))
        self.step("draft", "replanning", approval=None, key=None, stage=None)

    def plan(self):
        s = self.s
        action = "draft" if s["phase"] == "draft" else "review"
        row = self.model("shogun."+action, lambda:self.c.shogun(action, s["plan"]))
        phase = row["status"]
        if phase == "needs_input" or row.get("stuck"):
            if row.get("requests") or not row.get("findings"):
                return self.wait(row.get("requests") or "Clarify the plan", None)
            return self.wait(row["findings"], None, findings=True)
        if action == "draft" and phase == "draft":
            return self.step("plan_review", "drafted")
        if phase == "revise":
            return self.repair("draft", "Shogun revision")
        if phase != "reviewed":
            return self.wait("Unexpected Shogun status "+phase, None)
        try:
            s["stages"] = stages((Path(s["plan"])/"plan.md").read_text(encoding="utf-8"))
        except Stop as exc:
            return self.wait(str(exc), None)
        self.step("awaiting_approval", "review complete", key=binding(s), approval=None)

    def start(self):
        s = self.s
        self.check(reviewed=True)
        cfg = s["models"]["niten"]
        args = [v for r in s["repos"] for v in ("--repo", r)]
        args.extend(v for name in s["stages"] for v in ("--stage", name))
        row = self.c.call("niten", "start", s["plan"], *args, "--reviewer", cfg["reviewer"],
                          "--effort", cfg["reviewer_effort"])
        if row["status"] != "implement" or row["stage"] != "1":
            raise Stop("Unexpected existing Niten execution. Inspect the upstream session.")
        self.step("work", "baseline captured", stage="1", evidence=[])

    def niten_status(self):
        s = self.s
        row = self.c.call("niten", "status", s["plan"])
        cfg = s["models"]["niten"]
        if (row["changed_sources"] or row["stages"] != s["stages"] or
                row["reviewer"] != cfg["reviewer"] or row["effort"] != cfg["reviewer_effort"]):
            raise Stop("Niten sources, stages or model settings changed")
        return row

    def work(self):
        s = self.s
        row = self.niten_status()
        if row["stage"] != s["stage"] or row["status"] in ("ask_user", "needs_input"):
            raise Stop("Niten is awaiting a decision or has advanced externally")
        evidence = self.model("niten.work", lambda:self.c.work(row))["data"]
        self.check()
        if evidence["blocked"]:
            return self.wait(evidence["blocked"], "work")
        if not all(isinstance(evidence.get(k), str) and evidence[k].strip()
                   for k in ("changes", "checks", "observations")):
            return self.wait("Incomplete execution evidence", "work")
        s["evidence"].append({"stage": s["stage"], **evidence})
        self.step("code_review", "implementation evidence captured")

    def code_review(self):
        s = self.s
        scope = s["stage"]
        if s["pending"] is None and scope == "final" and self.judged():
            return self.unchanged()  # before a call is reserved, so that no receipt is missing
        def review():
            live = self.niten_status()
            if live["stage"] != scope:
                raise Stop("Niten advanced outside Hakke")
            if scope == "final" and live["status"] == "complete":
                raise Stop("Niten reports complete, and no final review is due.")
            evidence = s["evidence"] if scope == "final" else s["evidence"][-1:]
            return self.c.call("niten", "review", s["plan"], "--stage", scope, stdin=encode(evidence))
        row = self.model("niten.review."+scope, review)
        status = row["status"]
        if status == "complete" and scope == "final":
            # A repair can restore the rejected files, and Niten can approve them once more.
            return self.unchanged() if self.judged(row) else self.step("verify", "Niten complete")
        if status in ("ask_user", "needs_input"):
            return self.wait(row.get("last_feedback") or row.get("open_findings"), None)
        if status == "revise":
            return self.repair("work", "Niten revision")
        if status == "final_review":
            return self.step("code_review", "final review due", stage="final")
        if status == "implement" and row["stage"] != scope:
            return self.step("work", "stage reviewed", stage=row["stage"])
        self.wait("Unexpected Niten status "+status, None)

    def verify(self):
        s = self.s
        live = self.niten_status()
        if live["status"] != "complete":
            raise Stop("Niten no longer reports complete. Inspect changes before replanning.")
        if s.get("verdict") == "IMPLEMENTATION_DEFECT" and self.judged(live):
            return self.unchanged()  # also a state that an earlier release saved at this step
        cfg = s["models"]["kagami"]
        replay = s["pending"] is not None
        data = self.model("kagami", lambda:self.c.call("kagami", s["plan"], "--niten",
                          self.c.deps["niten"]), units=2)
        self.check()
        live = self.niten_status()
        if live["status"] != "complete":
            raise Stop("Implementation changed during independent verification")
        verdict = data["verdict"]
        if replay or verdict != "BLOCKED":
            if any(not live.get(k) or data.get(k) != live[k] for k in ("version", "result_sha256")):
                return self.wait("Kagami receipt cannot be matched to this result. Verify again.", "verify")
        if verdict != "BLOCKED" and any(data.get(k) != cfg[k] for k in ("model", "effort")):
            return self.wait("Kagami profile changed", "verify")
        s.update(verdict=verdict, findings=data)
        if verdict == "PASS":
            result = Path(data["report"]).with_suffix(".md")
            return self.step("done", "independently verified", result=str(result))
        if verdict in HUMAN:
            return self.wait(data.get("reason") or data.get("checks"), "verify" if verdict == "BLOCKED" else None)
        if verdict not in ROUTES:
            return self.wait("Unknown verdict", "verify")
        if verdict != "IMPLEMENTATION_DEFECT":
            s.update(approval=None, key=None)
        self.repair(ROUTES[verdict], verdict)

    def drive(self, resumed=False):
        """`resumed`: the command is `resume`. No other command plans from the brief of a research-only run."""
        s = self.s
        actions = {"research": self.research, "researched": self.handoff, "draft": self.plan,
                   "plan_review": self.plan, "ready": self.start, "work": self.work,
                   "code_review": self.code_review, "verify": self.verify, "replan": self.replan}
        sealed = False
        while s["phase"] in actions:
            # A new brief waits for the user once. In a research-only run, every one does: the run keeps that
            # scope, so a recovery or a clarification stops here too, and so does the command that made the run
            # when another command sealed the brief first. In another run, a brief that needs no change waits,
            # before any plan call, if the run has built nothing. `resume` goes on.
            if s["phase"] == "researched" and (s.get("research_only") and (sealed or not resumed)
                                               or sealed and s.get("reuse") and untouched(s)):
                return
            if s["phase"] in ("ready", "work", "code_review", "verify"):
                self.check()
            sealed = s["phase"] == "research"
            actions[s["phase"]]()
