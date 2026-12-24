# Upgrade and roll back

This guide moves the set of Kurama 1.6.0 to the set of 1.7.0. From 1.5.1, follow [the guide of 1.6.0](https://github.com/killabayte/kurama/blob/v1.6.0/docs/upgrade.md) first.

[Issue #70](https://github.com/killabayte/kurama/issues/70) holds the full commit of each project, the evidence and the state of the release. **Use this guide only after the issue calls the set released.** Before that, the tags below may not exist.

| Order | Project | From | To | Why this number |
| --- | --- | --- | --- | --- |
| 1 | Omokage | v1.0.0 | v1.0.1 | The skill denies the editing tools and says what `impact` can show. The CLI is unchanged |
| 2 | Shogun | v1.1.1 | v1.1.2 | The planner's call denies the editing tools. The reviewer runs without saved Codex memories |
| 3 | Shinobi | v1.1.1 | v1.1.2 | The skill denies the editing tools |
| 4 | Niten | v1.1.1 | v1.2.0 | The record of an acceptance has `details`, which Kagami reads. The reviewer's shell is read-only |
| 5 | Kagami | v1.1.0 | v1.2.0 | The judge reads the accepted findings, and a PASS covers them |
| 6 | Kurama | v1.6.0 | v1.7.0 | An unchanged repair pauses before Kagami. A research-only run stays one |
| 7 | Tengu | v1.0.1 | v1.1.0 | A review starts only with `/tengu` |

Omokage and Tengu are optional: a folder without them works, and the commands below skip a clone that is not there.

The rule for numbers: a minor number for a new command, a new field that another project reads or a changed gate, and a patch number for a fix or another default.

You need Python 3.9 or later, Git, Claude Code and Codex 0.145 or later.

**Before you upgrade:** Finish standalone Niten reviews where possible. Niten's reviewer now uses a read-only shell by default, even when your Codex configuration allows writes. Review `NITEN_REVIEW_SANDBOX` if your checks write files. Start Tengu explicitly with `/tengu`. Upgrade Niten and Kagami together before recording new acceptance decisions.

- **Reviews without saved memories.** Shogun's `review` and `consult`, its blind judge, and Niten's reviewer keep Codex's saved memories out and start no later memory generation. Your global instructions and the permissions of your MCP servers still apply. The packets of Omokage are another mechanism and work as before.
- **Editing tools.** `/shinobi` and `/omokage` now deny the editing tools from their invocation to the end of that turn of Claude Code, as `/kurama` and `/add-skill` already did, and Shogun's planner runs without them. Shell access stays. To renew the denial on a later turn, start your reply with `/kurama`, your decision and the run ID, or with `/add-skill` and your decision on the assessment already shown.
- **Research.** A new run that you start with `research` stops at each new brief until you continue with `resume ID`.
- **Repairs.** When a repair leaves the result that Kagami rejected unchanged, the run pauses. `resume ID --retry` runs the repair again.
- **Open questions.** Answer a question of Shogun in a Kurama run with `clarify ID`.
- **Reports.** Keep reports private. With `--memory`, the references, sources and coverage of an existing option and the IDs and levels of Shogun's findings now stay word for word. An empty `impact` of Omokage does not show that nothing depends on a fact.

## What works with what

These are results with simulated clients. A combination that is not listed is untested.

| Combination | Result |
| --- | --- |
| Kurama 1.6.0 with Shogun 1.1.2, Shinobi 1.1.2, Niten 1.2.0, Kagami 1.2.0 and Omokage 1.0.1 | Works |
| Kurama 1.7.0 with Shogun 1.1.1, Shinobi 1.1.1, Niten 1.1.1, Kagami 1.1.0 and Omokage 1.0.0 | Works, with the earlier behaviour of each sibling |
| Kagami 1.2.0 with Niten 1.1.1 | The acceptance path works with the three earlier fields: scope, note and feedback. Two of Kagami's 34 family tests need the text of the findings and fail with this Niten |
| Kagami 1.1.0 with Niten 1.2.0 | Works. The record has `details`, and this Kagami does not read them |
| Kurama 1.7.0 without Omokage | Works. `--memory` needs Omokage |

Kurama never starts Tengu, so no combination above includes it.

## Before you switch

1. Start no new run, and let running commands end. Kurama works only while a command runs, so nothing else needs a pause.
2. Run `kurama list` in each worktree that you use. Finish the runs that are in implementation if you can. For every other unfinished run, note `phase`, `plan` and `approval_key` from `status ID`.
3. In the folder with the clones, record the set that works now in `previous-set-1.6.0`. Do this once. The file is your way back. A `previous-set` file from an earlier upgrade holds older commits: leave it alone. Go on only when the new file lists every clone that you have. Tengu and Omokage are optional. `record` writes the file as a whole or not at all:

```sh
record() {
  local r changes head
  test ! -e previous-set-1.6.0 || { echo "previous-set-1.6.0 exists. Keep it."; return 1; }
  for r in kurama kagami niten shinobi shogun tengu omokage; do
    test -d $r || case $r in tengu|omokage) continue;; esac
    changes=$(git -C $r status --porcelain) && test -z "$changes" && head=$(git -C $r rev-parse HEAD) \
      || { echo "Stopped: $r is missing or has local changes" >&2; return 1; }
    echo "$r $head"
  done > previous-set.new && mv previous-set.new previous-set-1.6.0 && cat previous-set-1.6.0
}
record
```

Keep the clones, the worktrees and `KURAMA_HOME` where they are. A run stores the path of its clones, and `--family` applies to new runs only. Copy no run data and no approval: both stay valid.

## Switch

Copy the block "Release set" from the issue into `release-set-1.7.0`: seven rows of `name commit`, in the order of the table above. `use FILE` checks every row and every clone first, then checks out the commits in the order of the file:

```sh
use() {
  local r sha rows changes
  rows=$(grep -v '^[[:space:]]*$' "$1") || { echo "Stopped: $1 is missing or empty"; return 1; }
  if echo "$rows" | grep -qvE '^(kurama|kagami|niten|shinobi|shogun|tengu|omokage) [0-9a-f]{40}$' \
      || test -n "$(echo "$rows" | cut -d' ' -f1 | sort | uniq -d)"; then
    echo "Stopped: $1 needs rows of one project and one full commit, each project once"; return 1
  fi
  for r in kurama kagami niten shinobi shogun tengu omokage; do
    if echo "$rows" | grep -q "^$r "; then
      test -d $r || case $r in tengu|omokage) continue;; *) echo "Stopped: no clone of $r here"; return 1;; esac
      sha=$(echo "$rows" | grep "^$r " | cut -d' ' -f2)
      changes=$(git -C $r status --porcelain 2>/dev/null) && test -z "$changes" \
        || { echo "Stopped: $r has local changes, or git status failed there"; return 1; }
      test "$(git -C $r cat-file -t "$sha" 2>/dev/null)" = commit || { echo "Stopped: $r has no commit $sha"; return 1; }
    elif test -d $r; then
      echo "Stopped: $1 has no row for $r"; return 1
    else
      case $r in tengu|omokage) ;; *) echo "Stopped: $1 has no row for $r"; return 1;; esac
    fi
  done
  for r in $(echo "$rows" | cut -d' ' -f1); do
    test -d $r || continue
    sha=$(echo "$rows" | grep "^$r " | cut -d' ' -f2)
    git -C $r checkout -q --detach "$sha" && test "$(git -C $r rev-parse HEAD)" = "$sha" \
      || { echo "Stopped at $r"; return 1; }
    echo "$r $sha"
  done
}
for r in $(cut -d' ' -f1 previous-set-1.6.0); do git -C $r fetch -q origin --tags || echo "$r: no fetch"; done
use release-set-1.7.0 && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

`use` changes nothing until every row and every clone has passed its checks. After `Stopped`, start no run. Repair the cause and repeat the last line, or [roll back](#roll-back). `doctor` must say `"ready": true`. It checks that the parts are there, not their versions: the rows that `use` prints are the proof. Installed links point into the clones, so they need no new install.

In each worktree with an unfinished run, `status ID` must show the `phase`, `plan` and `approval_key` that you noted. Then follow its `next`:

| The run stands at | Go on with |
| --- | --- |
| `researched` | `resume ID`, or `stop ID` when an existing option is enough and `can_stop` is true |
| `awaiting_approval` | `approve ID KEY` with the key that you have |
| `ready` | `implement ID` |
| A call without a saved step | `resume ID`. It uses a saved reply. If it says `Interrupted call`, inspect the worktree for partial changes, then `resume ID --retry` |
| A used-up call budget | `resume ID --extend N` |
| `needs_input` | Read the reason. When `next` offers it, `resume ID --retry` repeats the step: after an unchanged repair it runs the repair again. Otherwise, for example after a requirement conflict, `clarify ID` reads a new message on stdin, ends the approval and starts research again |
| `done` | Nothing. `verify ID` starts a new acceptance check and drops the saved result and verdict first: see "Accepted findings" below |
| `stopped` | Nothing. `clarify ID` with a new message on stdin opens it again |

- **Memory.** A run with memory whose approved work is unfinished asks for a fresh Omokage check before it goes on. An old or used check never counts.
- **Models.** No default changed in this release. An unfinished run goes on with the models that it started with.
- **Research.** A run that 1.6.0 started with `research` does not become research-only by the switch: a recovery or a clarification of it can still go on to a plan. A run that 1.7.0 starts with `research` stops at each brief until its first handoff to Shogun: once `resume ID` plans from a brief, the run goes on like any other.
- **Accepted findings.** A PASS of Kagami covers the decisions that you took in Niten. From Niten 1.2.0 on, an acceptance keeps the text of its findings in `details`, and Kagami 1.2.0 counts that text. For a result that did not change otherwise:

| The acceptance in Niten | The PASS was written by | Holds under Kagami 1.1.0 | Holds under Kagami 1.2.0 |
| --- | --- | --- | --- |
| Has no text of its findings (Niten 1.1.1 and earlier) | Either | Yes | Yes |
| Has the text (Niten 1.2.0) | Kagami 1.1.0 | Yes | No |
| Has the text (Niten 1.2.0) | Kagami 1.2.0 | No | Yes |

To ask whether a PASS still holds, set `PLAN` to the `plan` of `status ID`, which is the folder of the Shogun run, and run in the folder with the clones:

```sh
python3 kagami/skills/kagami/scripts/kagami.py status "$PLAN" --niten "$PWD/niten/skills/niten/scripts/niten.py"
```

`--niten` names Niten's helper in the clones. Kurama's installer links only the Kurama skill, and without the option Kagami looks for an installed Niten: when there is none, it says `holds: false` because it cannot ask Niten.

When `holds` is false, read `note` and `detail` first. If the cause is a missing helper, name it as above. If the PASS does not hold, get a new check from the Kagami that you now use before you rely on the delivery: `verify ID` starts one. It drops the saved result and verdict of the run first, and it needs Niten to report `complete`. A commit after Niten's final review reopens that review, so check before you commit. Never remove `details` from a record and never edit a report to make the check pass. Without a new check, a `done` that Kurama saved stays what it was: the record of that check.

## Roll back

Start no new run, and let running commands end. Do not record the set again: `previous-set-1.6.0` must keep the old commits.

Before you go back, under 1.7.0:

- Finish each run that was started with `research`, or leave it paused until you return. Kurama 1.6.0 keeps the mark of such a run and does not act on it, so a recovery or a clarification there goes on to a plan. If 1.6.0 planned from such a run and you return to 1.7.0, a later clarification stops at the brief again, and `resume ID` goes on.
- Finish each repair that follows a verdict `IMPLEMENTATION_DEFECT` of Kagami, or leave that run alone until you return to 1.7.0. `status ID` shows the verdict. This covers a run that stands in implementation with that verdict, also after an interrupted call or a used-up call budget, and a pause after an unchanged repair. Do not continue such a run under 1.6.0: there `resume ID --retry` can send the unchanged result that Kagami rejected to Kagami again, and the run can end in `done`.
- Keep the acceptance records of Niten as they are. A PASS that Kagami 1.2.0 wrote for a result with accepted findings whose text Niten 1.2.0 recorded in `details` does not hold under Kagami 1.1.0: see the table above. Use Kagami 1.2.0 when the text of the accepted findings matters.

Then restore the recorded set, Kurama first, with the `use` function from above:

```sh
use previous-set-1.6.0 && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

Check `status ID` and go on with the same table, except for a run with an unfinished repair as named above. Approvals and receipts of 1.7.0 stay valid in 1.6.0, and Kurama 1.6.0 reads the results that 1.7.0 recorded. Whether Kagami confirms a PASS now is another question, which the table of accepted findings answers. Niten 1.1.1 reads a session that 1.2.0 wrote. Niten 1.1.1 leaves the sandbox of its reviewer to your Codex configuration again, and the reviewers of Shogun 1.1.1 and Niten 1.1.1 get Codex's saved memories again when your configuration has them on. Tengu 1.0.1 can be started by Claude from a request in plain words.
