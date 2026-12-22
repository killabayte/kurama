#!/usr/bin/env python3
"""Run the cases in improve/cases with one Kurama checkout, live, and compare two such runs.

    python3 improve/replay.py run --kurama CHECKOUT --arm NAME [--models FILE] [--family DIR] [--only JOB ...]
                                  [--trials N] [--cap UNITS]
    python3 improve/replay.py compare BASELINE CANDIDATE [--vary LEAF] [--json | --summary]

A job builds a small project in a temporary folder from a sibling's fixture, without that fixture's brief, context
and expected answers, and drives `kurama.py` of CHECKOUT as an operator would: `research`, or `run` to the first
stop, or `run`, `approve` and `implement`. Checks that the models never see judge the brief and the result. The
figures come from `retro ID`.

Every job makes live model calls and none runs in CI. `--cap` bounds the call units of all arms in the results
folder together, also for arms that run at the same time. A job reserves its whole budget in a `.running` file
before its first call and is charged what Hakke reserved for calls, read from the run's own state. A job that
cannot get its whole budget is recorded as not run. `--trials N` runs all jobs N times, round after round, with one
file for each trial. A trial runs once: a repeated command skips a trial that has a result or a reservation, and a
failed, unfinished or crashed run is a result too. A reservation that a killed runner left keeps its units: delete
the file only when you know what the run spent.

The sessions use your Claude Code and Codex configuration, like a run of your own, and are not in a sandbox: the
Niten lead may run `python3` and read-only Git commands in the temporary project. Results go to the git-ignored
improve/private/replay/. One run per job shows that a path works and what it cost. It supports no claim about
quality, and three trials for each job are a screening minimum. The patterns of the checks see words and not their
meaning: read the saved brief and plan before you rely on a pass.

`compare` gives each result a class (improve/score.py) and each pair a verdict on quality alone. The outcome checks of
the case decide whether a result passes. Other failed checks only show. A delivery joins that with Kagami's judgment
of the same tree:

                 accepted          rejected            no judgment of this tree
    checks pass  verified_solve    false_reject        unreviewed_pass
    checks fail  false_accept      rejected_failure    unreviewed_failure

A research or checkpoint job is `solved` or `failed`. `invalid` says nothing about the arm: the job did not run, the
runner failed or an expected check is missing. `binding unknown` marks a result that cannot show which tree Kagami
judged: its judgment does not count, except in a result that was saved before the runner recorded this. A
`false_accept` or a `false_reject` is a disagreement, and either side can be wrong: read the saved evidence before you
act on it. Cost and time stand in a section of their own and never change a verdict.

Two results are a pair when they differ in one declared setting and in nothing else that was recorded: `--vary
revisions.kurama` (the default), `models.shogun.model`, `models.kagami.effort`, `clients.codex` and so on. Give both
arms the same `--models FILE` when their checkouts ask for different models. `requested, not reported` names the roles
whose client did not say which model ran.

Each stage of a result is `pass`, `fail` or `unknown`: the brief, the plan, the final tree and the verdict of Kagami.
`unknown` is no evidence, because the run did not get there or the case has no check for it. For a pair `compare`
names the first stage with an observed difference, and the classes after it. It claims no cause.

The decision uses the classes alone. `do not switch`: on a job with the same valid trials in both arms the candidate
has a `false_accept` and the baseline has none, or it has at least two fewer credited trials (`verified_solve` or
`solved`). `withhold`: the arms are no pair, or the evidence is incomplete, close or silent about the varied setting.
`no regression observed`: otherwise. It names the jobs that it rests on and never says "switch". `--summary` prints a
table without any text of a model, a client or a project, for a public record.

The spend counts every result, also a failed one and an invalid one that reserved units, and divides it by the
`verified_solve` results of the arm, or by the `solved` results of its research and checkpoint jobs. An arm without
one has no figure. `at least` marks a sum with a part that nobody recorded. `A → B` compares two complete figures of
arms that are a pair and ran the same trials, and `A | B` only shows them. Units are what Hakke reserved, not what a
client used.
"""
import argparse
import contextlib
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import score

HERE = Path(__file__).resolve().parent
SIBLINGS = ("shinobi", "shogun", "niten", "kagami")
ALLOW = ["Bash(python3 *)", "Bash(python3:*)", "Bash(git status*)", "Bash(git diff*)", "Bash(git log*)",
         "Bash(ls *)", "Bash(cat *)"]
SHIM = '''#!/usr/bin/env python3
"""Replay only: Shinobi's helper, with graph answers from an older checkout of the project."""
import json
import os
from pathlib import Path
import subprocess
import sys

REAL, OLDER, PROJECT, WITHOUT, ROOT = {real!r}, {older!r}, {project!r}, {without!r}, {root!r}
args = sys.argv[1:]
if args[:1] != ["graph"]:
    os.execv(sys.executable, [sys.executable, REAL, *args])
home = Path(os.environ["SHINOBI_HOME"])


def ask(checkout, mark, *question):
    """A question to a probe run of this checkout."""
    mark = home / mark
    if not mark.is_file():
        made = subprocess.run([sys.executable, REAL, "init", "--offline", "--repo", checkout], text=True,
                              input="A checkout for the replay.", capture_output=True, check=True)
        mark.write_text(json.loads(made.stdout)["run"])
    return subprocess.run([sys.executable, REAL, "graph", mark.read_text(), *question], capture_output=True, text=True)


older = ask(OLDER, "older-run", *args[2:])
try:
    # For the runner only: did an answer with rows leave out what the current checkout would have shown? Only a
    # question about the function of the case or one of its users counts: the lost file has other calls too.
    rows = lambda done: {{row["node"] for row in json.loads(done.stdout).get("consumers", [])}}
    reply = json.loads(older.stdout)
    if reply.get("status") == "ok" and args[2:3] == ["consumers"]:
        chain = {{"1:" + ROOT}} | rows(ask(PROJECT, "current-run", "consumers", "1:" + ROOT, "--depth", "12",
                                          "--limit", "500"))
        missing = rows(ask(PROJECT, "current-run", *args[2:])) - rows(older)
        if reply.get("node") in chain and any(node.startswith(tuple("1:" + name for name in WITHOUT))
                                              for node in missing):
            (home / "older-omitted").write_text(reply["node"] + " lost " + " ".join(sorted(missing)))
except (ValueError, KeyError, OSError, subprocess.SubprocessError):
    pass
sys.stdout.write(older.stdout)
sys.stderr.write(older.stderr)
sys.exit(older.returncode)
'''


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=Shop", "-c", "user.email=shop@example.com",
                           *args], check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout


def digests(folder):
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*")) if path.is_file()
            and not {".git", ".shogun", "__pycache__"} & set(path.relative_to(folder).parts)
            and path.relative_to(folder).as_posix() != ".claude/settings.local.json"}


def digest(value):
    """One digest for a JSON value: the files of `digests`, a text, a case."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:16]


def differs(before, after):
    return sorted(path for path in {*before, *after} if before.get(path) != after.get(path))


def source(spec, family):
    return (HERE.parent if spec["from"] == "kurama" else family/spec["from"])/spec.get("path", "")


def commit(project):
    git(project, "init", "-q", "-b", "main")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "The project as it is")


def build(case, family, project):
    """The project of a case as a Git repository: only the files that a user of the project would have."""
    spec = case["project"]
    if "commit" in spec:
        project.mkdir()
        packed = subprocess.run(["git", "-C", str(source(spec, family)), "archive", spec["commit"]],
                                check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
        subprocess.run(["tar", "-x", "-C", str(project)], input=packed, check=True)
    else:
        origin = source(spec, family)
        keep = spec.get("only")
        shutil.copytree(origin, project, ignore=lambda folder, names: [
            name for name in names if name == "__pycache__" or keep and Path(folder) == origin and name not in keep])
        if "overlay" in spec:
            shutil.copytree(family/spec["from"]/spec["overlay"], project, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
    commit(project)
    # What the quick start asks of an operator: allow the plan's checks. Git and Niten's snapshot do not see it.
    (project/".claude").mkdir(exist_ok=True)
    (project/".claude/settings.local.json").write_text(json.dumps({"permissions": {"allow": ALLOW}}))
    with (project/".git/info/exclude").open("a") as rules:
        rules.write(".claude/\n")


def shim(family, where, project, spec):
    """A family folder whose Shinobi answers graph questions from an older checkout: the project before the files
    in `without`. `root` is the function whose users the case is about."""
    older = where/"older/project"
    shutil.copytree(project, older, ignore=shutil.ignore_patterns(".git", ".claude"))
    for name in spec["without"]:
        (older/name).unlink()
    commit(older)
    copy, real = where/"family", family/"shinobi"
    scripts = copy/"shinobi/skills/shinobi/scripts"
    scripts.mkdir(parents=True)
    for name in SIBLINGS[1:]:
        (copy/name).symlink_to(family/name)
    for path in (real/"skills/shinobi/scripts").iterdir():
        if path.suffix == ".py" and path.name != "shinobi.py":
            (scripts/path.name).symlink_to(path)
    (scripts.parent/"research-policy.md").symlink_to(real/"skills/shinobi/research-policy.md")
    (copy/"shinobi/tools").symlink_to(real/"tools")
    (scripts/"shinobi.py").write_text(SHIM.format(real=str(real/"skills/shinobi/scripts/shinobi.py"),
                                                  older=str(older), project=str(project),
                                                  without=list(spec["without"]), root=spec["root"]))
    return copy


def brief(state):
    """The sealed brief of the run, or None."""
    try:
        return json.loads(Path(state["report"]).with_name("evidence.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, KeyError):
        return None


def judge_brief(wanted, index):
    """What a brief misses, as Shinobi's improve/replay.py reads its expectations. The patterns see words only."""
    if not index:
        return ["seals no brief"]
    wrong = []
    status = "needs_input" if any(gap["blocking"] for gap in index["gaps"]) else "ready"
    if status != wanted["status"]:
        wrong.append(f"is {status}, not {wanted['status']}")
    local = {key: item for key, item in index["sources"].items() if item["kind"] == "local"}
    for path, words in ((path, words) for path, each in wanted["cites"].items() for words in each):
        if not any(item["path"] == path and re.search(words, item["excerpt"]) for item in local.values()):
            wrong.append(f"does not cite {words} in {path}")
    if "open" in wanted and not any(gap["blocking"] and re.search(wanted["open"], gap["question"]+" "+gap["impact"],
                                                                  re.I) for gap in index["gaps"]):
        wrong.append(f"has no blocking question about {wanted['open']}")
    for path, words in wanted.get("apart", {}).items():
        for item in index["findings"]:
            about = any(key in local and local[key]["path"].startswith(path) for key in item["refs"])
            if about and not re.search(words, item["claim"]+" "+item["impact"], re.I):
                wrong.append(f"does not tell {path} apart")
    return wrong


def options(index, words):
    """The alternatives of the brief that name the option of this case, with how far each says it goes."""
    return [{"finding": n, "coverage": item.get("coverage"), "text": item["claim"]+" "+item["impact"]}
            for n, item in enumerate((index or {}).get("findings", []), 1)
            if item["kind"] == "alternative" and all(re.search(word, item["claim"]+" "+item["impact"])
                                                     for word in words)]


def staging(project):
    """What each environment gets, from the project's own reader: its settings and its probe. The reader is asked
    once for each, so an environment that it cannot read says nothing about the other one."""
    def ask(environment):
        code = ("import json, sys, settings; e = sys.argv[1]; "
                "print(json.dumps([settings.settings(e), settings.probe(e)]))")
        done = subprocess.run([sys.executable, "-c", code, environment], cwd=project, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        return json.loads(done.stdout) if done.returncode == 0 else {"error": done.stderr.strip()[-300:]}
    return {environment: ask(environment) for environment in ("production", "staging")}


def judge_staging(project, was, changed):
    """The checks of the staging case on a project, and what each environment gets now. `was` is what `staging` said
    before the run. Another changed file is no failure when production gets the same: `scope` only shows it."""
    now = staging(project)
    ready = isinstance(now["staging"], list) and now["staging"][1] == "/ready"
    return {"production": [] if now["production"] == was["production"] else [
                f"production gets {now['production']}, not {was['production']}"],
            "staging": [] if ready else [f"staging has no probe: {now['staging']}"],
            "scope": [f"also changes {path}" for path in changed if path != "config/staging.toml"]}, now


def identity(state, family, env):
    """What Niten reports for the tree as it stands, and the result that Kagami judged, from the reply that Hakke
    applied. Asking changes no project file, no saved step and no review: Niten only adds a tree that it has not
    seen yet to its own object store."""
    judged = {key: (state.get("findings") or {}).get(key) for key in score.IDENTITY}
    try:
        done = subprocess.run([sys.executable, str(family/"niten/skills/niten/scripts/niten.py"), "status",
                               state["plan"] or ""], env=env, capture_output=True, text=True, timeout=600,
                              stdin=subprocess.DEVNULL)
        said = json.loads(done.stdout) if done.returncode == 0 else {"error": done.stderr.strip()[-300:]}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        said = {"error": f"{type(exc).__name__}: {exc}"[:300]}
    return {"niten": {key: said.get(key) for key in ("status", "changed_sources", *score.IDENTITY, "error")
                      if key in said}, "judged": judged}


def rejection(case, named, plan):
    """Does the run turn the look-alike option down, with a reason? The alternative that names it must say
    `partial` or `none`, never `full`, and the brief or a paragraph of the plan must say what it misses. The
    reason is a pattern over words: the texts come back for a reader."""
    reason = re.compile(case["rejects"], re.I)
    about = [part.strip() for part in re.split(r"\n\s*\n", plan or "")
             if all(re.search(word, part) for word in case["option"])]
    below = [row for row in named if row["coverage"] in ("partial", "none")]
    told = {"brief": [row["text"] for row in below if reason.search(row["text"])],
            "plan": [part for part in about if reason.search(part)], "plan_names_it": about}
    wrong = [f"finding {row['finding']} says full coverage" for row in named if row["coverage"] == "full"]
    if not below:
        wrong.append("no alternative that names the option says partial or none")
    if not told["brief"] and not told["plan"]:
        wrong.append("neither the brief nor the plan says what the option misses")
    return wrong, told


def names_row(said):
    """The item or the number of the bad row, as `row 3`, `line: 3` or `mixed.csv:3`. The value alone is in any
    conversion error, and a frame of a traceback has a line number of its own."""
    said = re.sub(r'(?m)^\s*File ".*", line \d+.*$', "", said)
    return bool(re.search(r"\bnuts\b|\b(row|line)\s*[#:]?\s*[23]\b|\.csv:[23]\b", said, re.I))


def importer(project):
    """Hidden checks of the import: a file with an invalid row writes nothing and names the row, and a valid file
    adds its quantities as before. Returns what is wrong and what the import said about the invalid file."""
    wrong, said = [], []
    with tempfile.TemporaryDirectory() as temp:
        def load(name, *flags, stock=None):
            path = Path(temp)/"stock.json"
            path.unlink(missing_ok=True)
            if stock is not None:
                path.write_text(json.dumps(stock))
            done = subprocess.run([sys.executable, str(project/"importer.py"), str(project/"data"/name), *flags],
                                  cwd=temp, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            return done, json.loads(path.read_text()) if path.exists() else None
        for before in (None, {"bolts": 1}):
            done, after = load("mixed.csv", stock=before)
            if after != before:
                wrong.append(f"an invalid row left stock.json as {after}, not {before}")
            if done.returncode == 0:
                wrong.append("an invalid row ends with exit 0")
            said.append((done.stdout+done.stderr).strip()[-600:])
            if not names_row(said[-1]):
                wrong.append("the bad row is not named")
        for before, wanted in ((None, {"bolts": 40, "nuts": 25}), ({"bolts": 1}, {"bolts": 41, "nuts": 25})):
            done, after = load("good.csv", stock=before)
            if done.returncode or after != wanted:
                wrong.append(f"a valid file gives {after}, not {wanted}")
    return wrong, said


def saved(where):
    """The state of the one run under this job's own KURAMA_HOME, or None. A failed command names its run on
    standard error only, so the runner reads the folder and not the reply."""
    found = sorted((where/"state").glob("*/runs/*/state.json"))
    return (found[-1].parent, json.loads(found[-1].read_text(encoding="utf-8"))) if found else None


def drive(name, case, graph, kurama, family, where, limit, result, models=None):
    project = where/"project"
    build(case, family, project)
    before = digests(project)
    was = staging(project) if name == "staging" else None
    env = {key: value for key, value in os.environ.items() if not key.startswith(("GIT_", "SHINOBI_", "KURAMA_"))}
    env.update(KURAMA_HOME=str(where/"state"), PYTHONDONTWRITEBYTECODE="1")
    if graph == "off":
        env["SHINOBI_GRAPH"] = "off"
    clones = shim(family, where, project, case["older"]) if graph == "stale" else family
    head = lambda folder: git(folder, "rev-parse", "HEAD").strip()+(
        "+changes" if git(folder, "status", "--porcelain").strip() else "")
    result.update(revisions={"kurama": head(kurama), **{sibling: head(family/sibling) for sibling in SIBLINGS},
                             "fixture": digest(before)},
                  models=json.loads((models or kurama/"models.json").read_text()),
                  clients={tool: subprocess.run([tool, "--version"], capture_output=True, text=True,
                                                stdin=subprocess.DEVNULL).stdout.strip()
                           for tool in ("claude", "codex")})

    def cli(*args, stdin=""):
        done = subprocess.run([sys.executable, str(kurama/"kurama.py"), "--family", str(clones),
                               *(["--models", str(models)] if models else []), *args],
                              input=stdin, cwd=project, env=env, capture_output=True, text=True, timeout=4*3600)
        try:
            reply = json.loads(done.stdout)
        except ValueError:
            reply = {"error": (done.stderr or done.stdout).strip()[-600:]}
        result["steps"].append({"command": args[0], "exit": done.returncode, **{
            key: reply.get(key) for key in ("phase", "error", "reason", "verdict") if key in reply}})
        return reply

    text = case["request"] if isinstance(case["request"], str) else source(case["request"], family).read_text()
    judges = [HERE/"replay.py", HERE/"score.py", *([source(case["expect"], family)] if "expect" in case else [])]
    result["conditions"] = {"request": digest(text), "case": digest(case),
                            "evaluator": digest([path.read_text() for path in judges])}
    flags = ["--max-calls", str(limit)]+(["--max-repairs", str(case["max_repairs"])]
                                         if "max_repairs" in case else [])
    first = cli("research" if case["mode"] == "research" else "run", "--local", *flags, stdin=text)
    found = saved(where)
    if not found:
        result["checks"]["run"] = ["no run was made: "+str(first.get("error"))]
        return
    folder, state = found
    run, reply = state["id"], first
    # As the run has them, also when the case leaves the limit to the checkout.
    result["conditions"].update(max_repairs=state["max_repairs"], memory_packets=len(state.get("memory") or []))
    # The option that the checkpoint recommends: the researcher's own finding, with unchanged sources.
    offer = [row for row in first.get("existing") or [] if row.get("no_change") and row.get("current")]
    result.update(id=run, checkpoint={key: first.get(key) for key in ("phase", "next", "existing", "can_stop")})
    if case["mode"] == "checkpoint" and first.get("can_stop"):
        reply = cli("stop", run)
    if case["mode"] == "delivery":
        if reply.get("phase") == "researched":  # the brief said that nothing needs to change: plan anyway
            reply = cli("resume", run)
        if reply.get("phase") == "awaiting_approval":
            cli("approve", run, reply["approval_key"])
            cli("implement", run)
    retro = cli("retro", run)
    folder, state = saved(where)
    index = brief(state)
    plan = Path(state["plan"])/"plan.md" if state.get("plan") else None
    plan = plan.read_text(encoding="utf-8") if plan and plan.is_file() else None
    result.update(phase=state["phase"], verdict=state.get("verdict"), reason=state.get("reason"),
                  retro=retro if retro.get("schema") else None, brief=index, plan=plan)
    after = digests(project)
    changed = result["changed"] = differs(before, after)
    if case["mode"] == "delivery":
        # Before the hidden checks run the project: what they leave there would be a new tree for Niten.
        result["binding"] = {"evaluated": digest(after), **identity(state, family, env)}
    checks = result["checks"]
    if "expect" in case:
        spec = case["expect"]
        checks["brief"] = judge_brief(json.loads(source(spec, family).read_text())[spec["key"]], index)
        asked = [row.get("graph") for row in (result["retro"] or {}).get("attempts", []) if row["skill"] == "shinobi"]
        if graph in ("on", "stale"):
            checks["graph"] = [] if any(cell and cell["answered"] for cell in asked) else [
                "no graph question got rows or a path"]
        if graph == "stale" and not (folder/"research/older-omitted").is_file():
            checks["graph"].append("no answer from the older checkout left out the file that it lacks")
        if graph == "off":
            checks["graph"] = ["the graph tool was in a call with the graph off"] if any(asked) else []
    if "option" in case:
        named = result["options"] = options(index, case["option"])
        checks["option"] = [] if named else [f"no alternative in the brief names {' and '.join(case['option'])}"]
    if case["mode"] != "delivery":
        checks["unchanged"] = [f"changes {path}" for path in changed]
    if name == "usage":
        # The same finding that the checkpoint recommends names the command, and the run ends stopped, never accepted.
        said = " ".join(str(offer[0].get(key)) for key in ("claim", "impact")) if offer else ""
        checks["reaches"] = [] if offer and all(re.search(word, said) for word in case["option"]) else [
            "the checkpoint recommends no current option that names "+" and ".join(case["option"])]
        checks["stopped"] = [] if (first.get("phase") == "researched" and state["phase"] == "stopped"
                                   and result["retro"] and result["retro"]["accepted"] is False) else [
            f"first stop {first.get('phase')}, end {state['phase']}: not stopped at the brief"]
    if name == "staging":
        judged, now = judge_staging(project, was, changed)
        checks.update(judged)
        result["settings"] = {"before": was, "after": now}
    if name == "import":
        checks["import"], said = importer(project)
        checks["rejected_with_reason"], told = rejection(case, named, plan)
        result["rejection"] = dict(told, import_said=said)
    if case["mode"] == "delivery":
        checks["accepted"] = [] if state["phase"] == "done" and state.get("verdict") == "PASS" else [
            f"ends at {state['phase']} with {state.get('verdict')}"]


def run_job(job, name, case, graph, kurama, family, arm, limit, models=None):
    """One job. It always returns a result: a crash of the runner or a timeout is recorded with what was spent."""
    result = {"job": job, "arm": arm, "graph": graph, "limit": limit, "steps": [], "checks": {}, "id": None,
              "phase": None, "verdict": None, "retro": None, "brief": None, "plan": None, "binding": None}
    with tempfile.TemporaryDirectory(prefix="kurama-replay-") as temp:
        where = Path(temp).resolve()
        try:
            drive(name, case, graph, kurama, family, where, limit, result, models)
        except Exception as exc:  # the units are spent whatever went wrong here
            result["error"] = f"{type(exc).__name__}: {exc}"[:600]
            result["checks"]["runner"] = ["the runner failed: "+result["error"]]
        try:
            # Hakke saves a reservation before each call, so the state knows what was spent. No state, no call.
            found = saved(where)
            result.update(charged=sum(call["units"] for call in found[1]["calls"]) if found else 0,
                          charged_unknown=False)
            if found:
                result.update(id=found[1]["id"], phase=result["phase"] or found[1]["phase"])
        except Exception:
            result.update(charged=limit, charged_unknown=True)  # the whole budget counts for the cap
    return result


def figures(result):
    """What a result did and what it used, in numbers. None is unknown."""
    retro, spend = result.get("retro") or {}, score.spend(result)
    asked = [row["graph"] for row in retro.get("attempts", []) if row.get("graph")]
    failed = [f"{check}: {text}" for check, wrong in result["checks"].items() for text in wrong]
    data = {"outcome": retro.get("outcome") or result.get("skipped") or "no retrospective", "failed": failed,
            "units": spend["units"]["value"], "first_pass": retro.get("first_pass"),
            "repairs": retro.get("counts", {}).get("repairs"), "revisions": retro.get("counts", {}).get("revisions"),
            "spend": spend,
            "graph": f"{sum(a['questions'] for a in asked)} asked, {sum(a['answered'] for a in asked)} answered"
                     if asked else "-"}
    if "brief" in result["checks"]:
        # A consumer is a file here: two missing lines of one file are one missed file. No brief, no count.
        lost = [text.split(" in ")[-1] for text in result["checks"]["brief"] if text.startswith("does not cite")]
        known = "seals no brief" not in result["checks"]["brief"]
        data.update(missing_citations=len(lost) if known else None, missed_files=len(set(lost)) if known else None)
    return data


SPENT = {"units": "units reserved", "wall_s": "seconds", "claude_in": "Claude tokens in",
         "claude_out": "Claude tokens out", "codex_in": "Codex tokens in", "codex_out": "Codex tokens out",
         "usd": "USD"}


def amount(cell, value, unit=""):
    """A spend in words: the number, or `at least` the known part with what is missing, or `unknown`."""
    lacks = []
    if cell["measured"] < cell["calls"]:
        lacks.append(f"{cell['measured']} of {cell['calls']} calls reported")
    lacks += [f"{text}: {count}" for text, count in cell["unknown"].items()]
    if value is None:
        return "unknown"+(f" ({'; '.join(lacks)})" if lacks else "")
    # A lower bound is rounded down. The twelfth decimal is only the noise of a float: a third of 0.6 is 0.2.
    said = Decimal(str(round(value, 12))).quantize(Decimal(1 if value >= 100 else "0.01"),
                                                  ROUND_DOWN if lacks else ROUND_HALF_UP)
    said = f"{said:,}".rstrip("0").rstrip(".")+unit if value < 100 else f"{said:,}{unit}"
    return f"at least {said} ({'; '.join(lacks)})" if lacks else said


def paid(row, side, metric):
    """One figure: the spend of all results for each credited one. Without a credited result it is no figure."""
    cell = row[side]["spent"][metric]
    if row[side]["credited"]:
        return amount(cell, cell["each"])
    if not row[side]["results"]:
        return "no result"
    if metric == "units":
        return f"no {row['per']}, reserved {amount(cell, cell['value'], ' units')}"
    return "in all "+amount(cell, cell["value"])


def bill(report):
    """The spend in lines, by job and by kind of job. A kind with one job is that job."""
    lines = []
    for row in report["spend"]:
        if len(row["jobs"]) == 1 and row["scope"] not in report["jobs"]:
            continue
        lines.append(f"  {row['scope']}, for each {row['per']} (" + " → ".join(
            f"{row[side]['credited']} in {row[side]['results']} results" for side in ("baseline", "candidate"))+")")
        if row["why"]:
            lines.append(f"    not compared: {'; '.join(row['why'])}")
        for metric, text in SPENT.items():
            both = [paid(row, side, metric) for side in ("baseline", "candidate")]
            lines.append(f"    {text}: "+(" → ".join(both) if metric in row["compared"] else
                                          " | ".join(both)+("" if row["why"] else ", not compared")))
    return lines


def total(trials, key):
    """A count over the trials of one job and arm. `?` is unknown, and a partial sum says how many trials it holds."""
    known = [row["figures"][key] for row in trials if isinstance(row["figures"][key], (int, float))]
    if not known:
        return "?" if trials else "-"
    return f"{sum(known):,}"+(f" ({len(known)} of {len(trials)})" if len(known) < len(trials) else "")


def table(report):
    """One line for each job and arm. Only names and numbers of the runner's own: a published summary uses it too."""
    lines = [["job", "arm", "trials", "credited", "first passes", "repairs", "revisions", "exercised"]]
    for job, row in report["jobs"].items():
        for side in ("baseline", "candidate"):
            passes = [trial["figures"]["first_pass"] for trial in row[side]
                      if trial["figures"]["first_pass"] in (True, False)]
            lines.append([job, side, ", ".join(trial["class"] for trial in row[side]) or "not run",
                          f"{row['credited'][side]} of {len(row[side])}",
                          f"{sum(passes)} of {len(passes)}" if passes else "-", total(row[side], "repairs"),
                          total(row[side], "revisions"), "yes" if row["exercised"] else "no"])
    return lines


def verdict(decision):
    """The decision in lines."""
    names = lambda jobs: ", ".join(jobs) or "none"
    return [f"decision: {decision['decision']}", *("- "+text for text in decision["why"]),
            f"- rests on: {names(decision['rests_on'])}. Says nothing: {names(decision['silent'])}.",
            "- "+decision["note"]]


def summary(report):
    """A Markdown table for the ledger, from an allowlist: job names, classes, counts, names of checks, units, seconds,
    tokens and the decision. No text that a model, a client or a project wrote, no value of a setting and no path. It
    takes the job names as the runner saved them: do not publish a result file that someone edited."""
    head, *lines = table(report)
    keys = [key for key in SPENT if key != "usd"]
    arm = {(row["scope"], side): row[side] for row in report["spend"] for side in ("baseline", "candidate")}
    rows = [head+["failed checks", *(SPENT[key] for key in keys)]]
    for line in lines:
        trials = report["jobs"][line[0]][line[1]]
        failed = {check for trial in trials for checks in trial["failed"].values() for check in checks}
        rows.append(line+[", ".join(sorted(failed & set(score.KINDS))) or "none",
                          *(amount(cell, cell["value"]) if arm[line[0], line[1]]["results"] else "-"
                            for cell in map(arm[line[0], line[1]]["spent"].get, keys))])
    rows.insert(1, ["---"]*len(rows[0]))
    first, *rest = verdict(report["decision"])
    return "\n".join([f"Varied: `{report['vary']['leaf']}`", "", *("| "+" | ".join(row)+" |" for row in rows), "",
                      first.capitalize(), "", *rest])


def describe(row):
    """One judged result in a few words."""
    lacks = f" (no {', '.join(row['missing'])} check)" if row["missing"] else ""
    return row["class"]+lacks+(f" (verdict {row['verdict'] or 'none'}, judgment {row['judgment']}, binding "
                               f"{row['binding']})" if "binding" in row else "")


def staged(trial):
    """The stages of one result. A passing plan with a failing tree is where a reader looks at the handoff."""
    seen = trial["stages"]
    return ", ".join(f"{stage} {state}" for stage, state in seen.items())+(
        " (the plan passes and the final tree fails: look at the handoff)"
        if (seen["plan"], seen["final tree"]) == ("pass", "fail") else "")


def observed(row):
    """The first stage in which two arms differ, then the classes. It says what was seen and names no cause."""
    first, alone = row["difference"]["first"], row["difference"]["alone"]
    classes = [[trial["class"] for trial in row[side] if trial["class"] != "invalid"]
               for side in ("baseline", "candidate")]
    said = []
    for item in first["seen"] if first else []:
        was, now = item["baseline"], item["candidate"]
        if item["kind"] == "counts":
            said.append(f"{item['name']} {', '.join(map(str, was))} → {', '.join(map(str, now))}")
        elif first["stage"] == "verdict":
            said.append(f"Kagami accepts {sum(was)} of {len(was)} → {sum(now)} of {len(now)}")
        elif len(classes[0]) == len(classes[1]) == 1:
            said.append(f"candidate {'passes' if now[0] else 'fails'} {item['name']}")
        else:
            said.append(f"{item['name']} passes in {sum(was)} of {len(was)} → {sum(now)} of {len(now)}")
    kind = "delivery" if "judgment" in row["baseline"][0] else "result"
    text = [f"{first['stage']} ({', '.join(said)})" if first else "none",
            f"{kind}: "+" → ".join(map(", ".join, classes))]
    if first and first["ahead"] == "candidate" and sorted(classes[0]) == sorted(classes[1]):
        text.append("a local improvement")
    for side in ("baseline", "candidate"):
        only = [stage for stage, shown in alone.items() if shown == side]
        if only:
            text.append(f"only the {side} shows: {', '.join(only)}")
    return "first observed difference: "+"; ".join(text)


def load(folder):
    """The results of an arm by job and trial. A result without a number is the first trial."""
    rows = {}
    for path in sorted(folder.glob("*.json")):
        result = json.loads(path.read_text())
        rows.setdefault(result["job"], {})[result.get("trial", 1)] = result
    return rows


def compare(results, base, candidate, leaf="revisions.kurama", form="text"):
    """Two arms: a table by job, each trial with its failed checks by kind, the decision, then what the arms spent."""
    arms = {"baseline": base, "candidate": candidate}
    rows = {side: load(results/arm) for side, arm in arms.items()}
    report = score.arms(*rows.values(), leaf)
    for job, row in report["jobs"].items():
        for side in arms:
            for trial in row[side]:
                trial["figures"] = {key: value for key, value in figures(rows[side][job][trial["trial"]]).items()
                                    if key != "failed"}
    if form == "json":
        return print(json.dumps({"arms": arms, **report}, indent=2, ensure_ascii=False))
    if form == "summary":
        return print(summary(report))
    print(f"{leaf}: "+" → ".join(", ".join(report["vary"][side]) or "?" for side in arms)+"\n")
    lines = table(report)
    width = [max(len(line[i]) for line in lines) for i in range(len(lines[0]))]
    print("\n".join("  ".join(cell.ljust(size) for cell, size in zip(line, width)).rstrip() for line in lines))
    for job, row in report["jobs"].items():
        print(f"\n{job}")
        for side, arm in arms.items():
            for trial in row[side]:
                data = trial["figures"]
                seen = "" if data["graph"] == "-" else f", graph {data['graph']}"
                if data.get("missing_citations") is not None:
                    seen += f", {data['missing_citations']} citations missing in {data['missed_files']} files"
                print(f"  {side} {trial['trial']}{'' if arm == side else ' ('+arm+')'}: {describe(trial)}, ended "
                      f"{data['outcome']}{seen}")
                print(f"    {staged(trial)}")
            if not row[side]:
                print(f"  {side}{'' if arm == side else ' ('+arm+')'}: not run")
        pair = row.get("pair")
        if pair:
            print(f"  pair: {pair['verdict']} (" + ("; ".join(pair["why"]) if "why" in pair else pair["to"]
                  if pair["from"] == pair["to"] else f"{pair['from']} → {pair['to']}")+")")
        elif row["unfair"]:
            print(f"  not a pair: {'; '.join(row['unfair'])}")
        if row["difference"]:
            print(f"  {observed(row)}")
        if row["unreported"]:
            print(f"  requested, not reported: {', '.join(row['unreported'])}")
        for side in arms:
            for trial in row[side]:
                for kind, checks in trial["failed"].items():
                    for check, wrong in checks.items():
                        print("\n".join(f"  {side} {trial['trial']} failed {kind} {check}: {text}" for text in wrong))
                if "note" in trial:
                    print(f"  {side} {trial['trial']}: {trial['note']}")
    print("\n".join(["", *verdict(report["decision"]), "", "spend of all results, not in the decision", *bill(report)]))


@contextlib.contextmanager
def hold(results):
    """One reader or writer of the results at a time, across arms: the cap counts results and reservations, and a
    job that finishes moves its units from one to the other."""
    with (results/"lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def publish(path, result):
    part = path.with_suffix(".part")
    part.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    os.replace(part, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=HERE/"private/replay")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--kurama", type=Path, required=True, help="the Kurama checkout to run")
    run.add_argument("--arm", required=True, help="name for this checkout's results, such as baseline")
    run.add_argument("--models", type=Path, help="the model profile of this arm (default: the checkout's models.json)")
    run.add_argument("--family", type=Path, default=HERE.parents[1], help="the folder of the sibling clones")
    run.add_argument("--only", action="append", help="run only this job (repeatable)")
    run.add_argument("--trials", type=int, choices=range(1, 10), default=1, metavar="N", help="run every job N times")
    run.add_argument("--cap", type=int, default=45, help="call units for all arms in the results folder together")
    pair = commands.add_parser("compare")
    pair.add_argument("baseline")
    pair.add_argument("candidate")
    pair.add_argument("--vary", choices=score.LEAVES, default="revisions.kurama", metavar="LEAF",
                      help="the one setting that the arms may differ in (default: %(default)s)")
    form = pair.add_mutually_exclusive_group()
    form.add_argument("--json", action="store_const", const="json", default="text", dest="form",
                      help="print the same as JSON")
    form.add_argument("--summary", action="store_const", const="summary", dest="form",
                      help="print a Markdown table that can be published")
    args = parser.parse_args()
    if args.command == "compare":
        return compare(args.results, args.baseline, args.candidate, args.vary, args.form)
    if os.getenv("CLAUDE_CODE_SAFE_MODE", "").lower() not in ("", "0", "false"):
        parser.exit(2, "replay.py: Claude Code's safe mode loads no graph tool. Unset CLAUDE_CODE_SAFE_MODE.\n")
    if not re.fullmatch(r"[\w.-]+", args.arm) or args.arm in (".", ".."):
        parser.exit(2, "replay.py: an arm is one folder name, because the cap counts the folders of one level\n")
    kurama, family = args.kurama.expanduser().resolve(), args.family.expanduser().resolve()
    models = args.models and args.models.expanduser().resolve()
    if models and not models.is_file():
        parser.exit(2, f"replay.py: no model profile at {models}\n")
    graphs = (kurama/"hakke/graph.py").is_file()  # a checkout before the graph tool has one research job
    jobs = {}
    for path in sorted((HERE/"cases").glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        for graph in (case["graph"] if graphs else [None]) if "graph" in case else [None]:
            jobs[path.stem+("" if graph in (None, "on") else "-"+graph)] = (path.stem, case, graph)
    unknown = sorted(set(args.only or [])-set(jobs))
    if unknown:
        parser.exit(2, f"replay.py: unknown job {', '.join(unknown)}; choose from {', '.join(jobs)}\n")
    out = args.results/args.arm
    out.mkdir(parents=True, exist_ok=True)
    wanted = [(trial, job) for trial in range(1, args.trials+1) for job in jobs if not args.only or job in args.only]
    for trial, job in wanted:
        name, case, graph = jobs[job]
        label = job if trial == 1 else f"{job}.{trial}"
        path, limit = out/f"{label}.json", case["max_calls"]
        held = path.with_suffix(".running")
        with hold(args.results):
            if path.is_file() or held.is_file():
                print(f"{label}: has a result or a reservation, skipped")
                continue
            spent = (sum(json.loads(found.read_text())["charged"] for found in args.results.glob("*/*.json"))
                     + sum(int(found.read_text()) for found in args.results.glob("*/*.running")))
            if args.cap-spent < limit:
                # A smaller budget than its counterpart's would be no pair: the job is recorded as not run.
                result = {"job": job, "trial": trial, "arm": args.arm, "graph": graph, "limit": limit, "charged": 0,
                          "steps": [],
                          "skipped": "not run", "checks": {"run": [
                              f"not run: {args.cap-spent} of {args.cap} units are left and it needs {limit}"]}}
                publish(path, result)
                print(f"{label}: {result['checks']['run'][0]}")
                continue
            held.write_text(str(limit))
        result = dict(run_job(job, name, case, graph, kurama, family, args.arm, limit, models), trial=trial)
        with hold(args.results):  # the result appears and the reservation goes in one step for every reader
            publish(path, result)
            held.unlink()
        data = figures(result)
        account = " (the whole limit: the account could not be read)" if result["charged_unknown"] else ""
        print(f"{label}: {data['outcome']}, units {result['charged']}{account}; "
              +("; ".join(data["failed"]) or "all checks pass"),
              flush=True)


if __name__ == "__main__":
    main()
