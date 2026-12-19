"""A synchronous state machine. Only one owner can advance a run at a time."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from shlex import quote
import sys

from .clients import Clients, screen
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


def next_action(s, folder):
    phase, run = s["phase"], s["id"]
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


def report(s, folder):
    return {**{k:s.get(k) for k in ("id", "phase", "stage", "report", "plan", "verdict", "reason",
            "repairs", "max_repairs", "max_calls", "updated", "result", "approval", "pending")},
            "run_dir": str(folder), "reserved_calls": spent(s), "next": next_action(s, folder),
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
        if receipt.is_file() and call["role"] in {"shinobi", "niten.work"}:
            response = read(receipt)
            row["claude_usage"] = response.get("usage")
            row["reported_usd"] = response.get("usd")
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

    def wait(self, message, retry):
        self.step("needs_input", "paused", reason=self.c.hide(message), retry=retry)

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
                if ((old == "final" and live["status"] == "complete")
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
                  plan=None, stage=None, result=None, verdict=None, report=None, repairs=0)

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

    def research(self):
        s = self.s
        if s["pending"] is None:
            self.c.exa()
        data = self.model("shinobi", self.c.research)["data"]
        if data["blocked"]:
            return self.wait(data["blocked"], "research")
        try:
            research, result = self.c.seal(data)
        except (ValueError, KeyError, TypeError, Stop) as e:
            return self.wait("Evidence rejected. "+str(e), "research")
        s.update(research=research, report=result["report"])
        if result["status"] != "ready":
            return self.wait(result["blockers"], "research")
        self.step("researched", "evidence sealed", last_rejection=None)

    def handoff(self):
        s = self.s
        result = self.c.call("shinobi", "handoff", s["research"], "--shogun", self.c.deps["shogun"])
        plan = Path(result["shogun_run"]).resolve(strict=True)
        if plan.parent != Path(s["repos"][0])/".shogun/plans":
            raise Stop("Unexpected handoff path")
        if str(plan) not in s["handoffs"]:
            s["handoffs"].append(str(plan))
        self.step("draft", "linked Shogun", plan=str(plan), approval=None, key=None, stage=None)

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
            return self.wait(row.get("requests") or row.get("findings") or "Clarify the plan", None)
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
        def review():
            live = self.niten_status()
            if live["stage"] != scope:
                raise Stop("Niten advanced outside Hakke")
            if scope == "final" and live["status"] == "complete":
                raise Stop("The verifier found a defect but no changed implementation was submitted.")
            evidence = s["evidence"] if scope == "final" else s["evidence"][-1:]
            return self.c.call("niten", "review", s["plan"], "--stage", scope, stdin=encode(evidence))
        row = self.model("niten.review."+scope, review)
        status = row["status"]
        if status == "complete" and scope == "final":
            return self.step("verify", "Niten complete")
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
        if self.niten_status()["status"] != "complete":
            raise Stop("Niten no longer reports complete. Inspect changes before replanning.")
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

    def drive(self, until_research=False):
        s = self.s
        actions = {"research": self.research, "researched": self.handoff, "draft": self.plan,
                   "plan_review": self.plan, "ready": self.start, "work": self.work,
                   "code_review": self.code_review, "verify": self.verify, "replan": self.replan}
        while s["phase"] in actions:
            if until_research and s["phase"] == "researched":
                return
            if s["phase"] in ("ready", "work", "code_review", "verify"):
                self.check()
            actions[s["phase"]]()
