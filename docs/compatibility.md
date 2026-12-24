# Compatibility of the seven projects

Where a project's CI uses siblings, it pins their commits. This check takes one commit of each of the seven projects and runs their offline tests against each other. Every model is a simulated client. The check says whether the handoffs work together. It says nothing about model quality, provider access or a real browser.

## Procedure

You need Bash, Git, Make and Python 3.12. Work in a new empty directory whose full path has no space. The clones and the one package install use the network. The tests do not.

1. Fix the set. Resolve the seven `main` branches once. To repeat a recorded set, write its rows into `set.txt` instead, one `name SHA` per line.

```sh
for r in kurama shogun niten shinobi kagami tengu omokage; do
  echo "$r $(git ls-remote https://github.com/killabayte/$r refs/heads/main | cut -f1)"
done > set.txt
date -u +%FT%TZ > resolved
```

2. Prepare clean checkouts, one Python environment with Omokage's packages and one without, and two traps. A trap stands in for `claude` or `codex` where a test forgets its simulated client. It records the name and fails.

```sh
W=$PWD; mkdir family bare home tmp logs traps
while read -r r sha; do
  git clone -q https://github.com/killabayte/$r family/$r && git -C family/$r checkout -q --detach $sha
  test $r = omokage || ln -s "$W/family/$r" bare/$r
done < set.txt
python3.12 -m venv with-omokage && with-omokage/bin/python -m pip install -q -r family/omokage/requirements.txt
python3.12 -m venv without-omokage
for c in claude codex; do
  printf '#!/bin/sh\necho %s >> "%s/traps/hits"\nexit 97\n' $c "$W" > traps/$c; chmod +x traps/$c
done
{ uname -sr; git --version; make --version | head -1; with-omokage/bin/python --version; with-omokage/bin/python -m pip freeze; } > versions
```

3. Run the registry check and every offline suite. On macOS, first run the `net` lines to deny every external address to the tests. Localhost stays open, because Shinobi's tests start a local server. Keep the computer awake: a memory check expires after 15 minutes, so a long sleep in the middle of `test_memory` can fail it. Elsewhere leave `net` empty: the simulated clients and the traps still hold.

```sh
net=
```

```sh
printf '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))(allow network-outbound (remote ip "localhost:*"))' > net.sb
net="sandbox-exec -f $W/net.sb"
```

```sh
job() {  # job NAME ENVIRONMENT PROJECT COMMAND...
  local name=$1 python=$2 project=$3; shift 3
  (cd "$W/family/$project" && env -i HOME="$W/home" TMPDIR="$W/tmp" LANG=en_US.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
    PATH="$W/$python/bin:$W/traps:/usr/bin:/bin" $net "$@") > "$W/logs/$name" 2>&1
  echo $? > "$W/logs/$name.exit"
}
F="FAMILY=$W/family"
(job registry with-omokage kurama python3 .claude/skills/add-skill/scripts/family.py check --family "$W/family"
 job kurama with-omokage kurama make test-family "$F"; job shogun with-omokage shogun make test) &
(job omokage with-omokage omokage make test-family "$F"; job niten with-omokage niten make test-family "$F") &
(job niten-callers with-omokage niten make test-callers "$F"; job shinobi with-omokage shinobi make test-family "$F") &
(job shinobi-callers with-omokage shinobi make test-callers "$F"; job kagami with-omokage kagami make test-family "$F") &
(job kurama-bare without-omokage kurama make test-family "FAMILY=$W/bare"; job tengu with-omokage tengu make test-family "$F") &
job kagami-callers with-omokage kagami make test-callers "$F" &
job shogun-callers with-omokage shogun make test-callers "$F" &
wait
```

4. Judge the result. The block prints one line per problem and then `PASS` or `FAIL`. The lines for `niten-callers` and `shogun-callers` fit a set with Niten's issue 20 and Shogun's issue 22: an earlier Niten runs one suite in that job, and an earlier Shogun has no such target.

```sh
bad=0; no() { echo "problem: $*"; bad=1; }
ends() {  # ends JOB SUMMARY: the job exited with 0, and its suites ended with exactly these lines
  test "$(cat "logs/$1.exit")" = 0 || no "$1 failed"
  test "$(grep -E '^(OK|FAILED|NO TESTS)' "logs/$1" | paste -sd, -)" = "$2" || no "$1 did not end with $2"
}
for n in kurama shogun niten shinobi kagami tengu; do ends $n "OK"; done
ends omokage "OK,OK"
# One skip, the memory test, where Omokage is not there or not linked.
for n in kurama-bare shinobi-callers; do ends $n "OK (skipped=1)"; done
for n in niten-callers kagami-callers; do ends $n "OK,OK (skipped=1)"; done
# Shogun's callers link Omokage, so nothing is skipped there.
ends shogun-callers "OK,OK,OK,OK"
grep -q "^test_memory .*skipped 'Needs an Omokage" logs/kurama-bare || no "the run without Omokage had it"
passed() {  # passed JOB TEST: ok on the line of the test, or on the next one when the test has a description
  awk -v t="$2" '/^test_[A-Za-z0-9_]+ \(/ {h = 0; if ($1 == t) {h = NR; n++}}
    h && NR <= h + 1 && / \.\.\. ok$/ {ok++; h = 0} END {exit !(n && ok == n)}' "logs/$1"
}
need() { local n=$1 t; shift; for t in "$@"; do passed $n $t || no "$n has no passing $t"; done; }
need kurama test_graph test_graph_off test_graph_fails test_refused_credential_file test_refused_private_path \
  test_refused_twice test_refused_within_limits test_refused_then_interrupted test_reuse_stop test_gate_and_drift \
  test_all test_conflict test_repair test_interruption test_rejected_final_review test_loop test_blocked test_memory
need omokage test_memory
need niten test_real_shogun_handoff test_provider_errors_resume_staleness_and_role_selection \
  test_rejected_reply_records_nothing_and_the_review_repeats test_a_delivery_is_held_against_its_browser_runs
need kagami test_blind_then_inspect test_only_the_accepted_final_notes_reach_turn_two
need shogun-callers test_full_pipeline test_real_shogun_handoff test_memory
grep -q '^Seven pins' logs/tengu || no "Tengu did not see seven projects"
test "$(cat logs/registry.exit)" = 0 && python3 - <<'PY' || no "the registry is incomplete, dirty or saw another set"
import json, sys
seen = json.load(open("logs/registry"))
want = dict(line.split() for line in open("set.txt"))
got = {name: row["revision"] for name, row in seen["projects"].items() if row["state"] == "present" and not row["dirty"]}
sys.exit(not (seen["complete"] is True and got == want and len(want) == 7))
PY
while read -r r sha; do
  head=$(git -C family/$r rev-parse HEAD) && test "$head" = "$sha" && dirt=$(git -C family/$r status --porcelain) \
    && test -z "$dirt" || no "$r is not a clean checkout of $sha"
done < set.txt
test ! -e traps/hits || no "a test called a real client name"
test $bad = 0 && echo PASS || { echo FAIL; false; }
```

`PASS` allows no release and moves no pin. The owner decides on both, and reads the limits in the scenario table first.

A missing or skipped test is a problem, never a pass. When a job fails, first look for `ModuleNotFoundError` or a missing command in its log: that is the setup, not the projects. Otherwise name the project that owns the failing handoff and the one test that shows it. Keep the logs private: they hold local paths and run IDs. A changed SHA makes the results of every job that uses that project void. Each project moves its CI pins in its own pull request.

### Prove that the check can fail

Break one handoff in a copy and run the delivery test against it. Here Niten stops reporting the digest of its accepted result. The block must print `caught`.

```sh
mkdir broken
for r in kurama shogun shinobi kagami tengu omokage; do ln -s "$W/family/$r" broken/$r; done
cp -R family/niten broken/niten
sed 's/result_sha256=/result_sha=/' family/niten/skills/niten/scripts/niten.py > broken/niten/skills/niten/scripts/niten.py
job broken with-omokage kurama env TEST_FAMILY="$W/broken" python3 -m unittest -v tests.test_pipeline.Pipeline.test_all
test "$(cat logs/broken.exit)" = 1 && grep -q '^FAIL: test_all ' logs/broken \
  && grep -q 'Kagami receipt cannot be matched to this result' logs/broken && echo caught
```

### At a release: pins, action runtimes and Python

The check runs the seven heads against each other. It does not look at the commit that each consumer's CI pins: `family.py check` tests only that a pin is an ancestor of its producer's head, so `complete: true` says nothing about how far a pin is behind. At each release of the set, after `PASS` and in the same directory, add this review to the release issue.

1. List every pin and its distance from the set. The block needs a set whose Kurama holds commit `9200c7c`: in an earlier one `family.pins()` returns the pins alone, and the block fails.

```sh
with-omokage/bin/python - <<'PY' > pins
import subprocess, sys
from pathlib import Path
sys.path.insert(0, "family/kurama/.claude/skills/add-skill/scripts")
import family
for consumer in "kurama shogun niten shinobi kagami tengu omokage".split():
    found, unread = family.pins(Path("family")/consumer)
    for slug, refs in sorted(found.items()):
        producer = slug.split("/")[-1]
        for ref in sorted(refs):
            count = subprocess.run(["git", "-C", f"family/{producer}", "rev-list", "--count", f"{ref}..HEAD"],
                                   capture_output=True, text=True).stdout.strip()
            print(f"{consumer} pins {producer} at {ref[:7]}: {count or 'unknown'} commits behind the set")
    for what in unread:
        print(f"{consumer}: not read, {what}")
PY
```

2. Record a decision for each pin that is behind: move it to the commit of the set, or keep it, with the reason. A distance of `unknown` means that Git could not count from the pin in the producer's checkout: find the cause before you decide. The owner approves the decisions. An approved pin moves after the set is frozen, in a pull request of its own for each consumer, never in the release itself.
3. Record each action and version that the workflows use. For each JavaScript action, record the Node.js runtime that its `action.yml` declares in `runs.using`. Record each deprecation that CI annotates and any different runtime that the runner reports using. Where the run does not identify the runtime it used, say so.

```sh
grep -ho 'uses: [^ ]*' family/*/.github/workflows/*.y*ml | sort | uniq -c
```

4. Record the lowest Python version on which the seven suites ran for this release, and the version that CI runs. Every README promises a lowest version, and CI tests one version only, so the promise holds as far as this record goes.
5. Ask the Codex CLI of the release whether the two memory switches still work, and record the printed lines with its version. Shogun's reviewer, Niten's reviewer and the blind judge of Shogun's improvement cycle pass `--disable memories` and `-c memories.generate_memories=false`. Shogun's and Niten's tests assert the switches of the two reviewers, and no test of Shogun's holds the judge's command. What the arguments do, only the CLI can say. The first command needs no Codex: it holds the three argument lists of the set against the copies in the check's own test, and it must run one test and end in `OK`. That test exists only with the variable, because Kurama's CI pins siblings from before the switches. The second command asks the CLI. Name the real `codex`, not a trap of step 2:

```sh
(cd family/kurama && TEST_CODEX_SOURCES="$W/family" python3 -m unittest tests.test_codex_memory.CodexMemoryCheck.test_the_real_sources)
$net python3 family/kurama/improve/codex-memory/check.py /path/to/codex --family family --keep codex-memory
```

Every comparison must end in `ok`. A line `no such store in this release` is no failure: the check prints it only after a control that completed, with every request read, and fell back to the first memory store. Each turn runs in a Codex home of its own against a stand-in provider that is bound to 127.0.0.1, with no account. The check is no part of `make test`, and it does not itself keep a Codex binary from another host. On macOS the `net` of step 3 does that; elsewhere the command runs without that denial, and the record says so. Then read `removed.txt` of one comparison for each memory store that the CLI has, under `codex-memory/`: it must hold the memory section and nothing else.

A `FAILED` comparison stops the release until its cause is known and a later run of the check has ended in `ok` for every comparison. The cause can be a memory that reaches a review, or memory work that still starts. It can also be a lost tool or instruction, or a measurement that tells nothing: a control that failed, a source, a home, a memory database or an event in a form that the check does not know, a body that it cannot read, a changed check of the judge's events. Find which it is before anything changes.

## Scenarios

| Scenario | Shown by | What it does not show |
| --- | --- | --- |
| Research with the graph on, off and unavailable | Kurama `test_graph`, `test_graph_off`, `test_graph_fails` | Whether a live researcher asks the graph |
| One automatic correction of a refused citation, no call beyond the budget, retries counted apart | Kurama `test_refused_credential_file`, `test_refused_private_path`, `test_refused_twice`, `test_refused_within_limits`, `test_refused_then_interrupted` | |
| An existing solution ends as `stopped`, with no edit and no acceptance | Kurama `test_reuse_stop` | |
| A change needs an approved Shogun plan, Niten and an independent Kagami check | Kurama `test_gate_and_drift`, `test_all`. Niten `test_real_shogun_handoff`. Kagami `test_blind_then_inspect` | |
| Clarification, repair, resume | Kurama `test_conflict`, `test_repair`, `test_interruption` | `test_conflict` ends where the run waits for a new approval, not at a delivery |
| An invalid or negative verdict blocks acceptance | Kurama `test_rejected_final_review`, `test_loop`, `test_blocked`. Niten `test_rejected_reply_records_nothing_and_the_review_repeats`, `test_provider_errors_resume_staleness_and_role_selection` | Whether a live reviewer still sends such a reply |
| Stale browser evidence is recognizable | Simulated: Niten `test_a_delivery_is_held_against_its_browser_runs` tells a repeated check, one marked as outdated and an old one shown as current apart. Kagami `test_only_the_accepted_final_notes_reach_turn_two` shows that the notes belong to the accepted review. With a real browser and a live executor: two deliveries in [Niten #15](https://github.com/killabayte/niten/pull/15), and both repeated the check on the final files | The live deliveries used Niten's own skill, not Kurama, whose lead has instructions of its own. No instruction asks for a repetition or for the tested version. The owner accepted this and keeps N14 in Niten's `improve/IDEAS.md` for the first real failure |
| `retro` reports outcome, usage and where the time went | Kurama `test_all`, `test_reuse_stop`, `test_repair`, `test_time_split` | |
| Tengu sees all seven projects without a review | Tengu `tests/family.py` | |
| Memory with Omokage, and the same path without it | Kurama `test_memory`, and the job `kurama-bare` | |

## Report of 2026-12-22

**`PASS`: every offline suite passes on the seven commits below.** They include Niten [#12](https://github.com/killabayte/niten/issues/12) and [#13](https://github.com/killabayte/niten/issues/13). A document cannot hold its own commit, so the report of a release is on its issue: [#21](https://github.com/killabayte/kurama/issues/21) for 1.5.1, [#41](https://github.com/killabayte/kurama/issues/41) for the 1.6.0 set and [#70](https://github.com/killabayte/kurama/issues/70) for the 1.7.0 set.

The branches were resolved at 07:21:47 UTC, and the last job ended at 07:25:45 UTC. The `net` rule for macOS was on.

| Project | Commit |
| --- | --- |
| Kurama | `69fe8b4644278eaa0a36f65908b1682a8105f36d` |
| Shogun | `9d6b91449fb8a08c46121c82b5329f63b8162472` |
| Niten | `64e5c8fc4aa84ead0dbd695f661834545a1be466` |
| Shinobi | `a21dc5e4b7c9300b86de3d2cfff14052468a77d2` |
| Kagami | `7562bdbbcc6c895023ad0056e6cf8ef6330ea788` |
| Tengu | `34c261ab5f873f65864b281f7b1d5c0103c5bd7e` |
| Omokage | `aebb0c7413864d76245b1879139b5e1e5fd362bc` |

Darwin 27.0.0, Python 3.12.16, Git 2.54.0, GNU Make 3.81, cryptography 51.0.1, cffi 2.1.1, pycparser 3.12.

| Job | Command | Tests | Result |
| --- | --- | --- | --- |
| `registry` | `family.py check` | | Complete, seven commits as above, nothing stale, no checkout behind a pin |
| `shogun` | `make test` | 47 | Pass, no skip |
| `kurama` | `make test-family` | 57 | Pass, no skip, `test_memory` ran |
| `niten` | `make test-family` | 25 | Pass, no skip |
| `shinobi` | `make test-family` | 66 | Pass, no skip |
| `kagami` | `make test-family` | 30 | Pass, no skip |
| `tengu` | `make test-family` | 7 | Pass, no skip, seven pins |
| `omokage` | `make test-family` | 12 and 57 | Pass, no skip, `test_memory` ran |
| `niten-callers` | `make test-callers` | 57 | Pass, 1 skip |
| `shinobi-callers` | `make test-callers` | 57 | Pass, 1 skip |
| `kagami-callers` | `make test-callers` | 66 and 57 | Pass, 1 skip |
| `kurama-bare` | `make test-family` without Omokage | 57 | Pass, 1 skip |

- **Skips.** The four skips are `test_memory`. It needs Omokage, and three `test-callers` targets do not link it. These targets do not print test names, so there the name follows from the same suite in `kurama-bare`. No skip hides a scenario: the test ran in `kurama` and `omokage`.
- **Known limit.** Kurama does not tell its lead to repeat a browser check after an edit or to name the version it saw. See the scenario table.
- **Control.** CI on Kurama `69fe8b4` [passed](https://github.com/killabayte/kurama/actions/runs/50999045122) with its pins: Shogun `9cda032`, Niten `a037aef`, Shinobi `1b1bc96`, Kagami `7562bdb`, Omokage `8caf183`. No pin changed.
- **The check can fail.** With Niten's `result_sha256` renamed in a copy, `test_all` fails: Kurama pauses at `needs_input` with `Kagami receipt cannot be matched to this result`.
- **Isolation.** External addresses were denied, and no trap was hit. No live model call, release or external write was part of the run.
- **Blockers.** None in the handoffs that the tests cover.
