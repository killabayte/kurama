# Upgrade and roll back

**Draft for Kurama 1.5.1. The tags in this guide do not exist yet.** [Issue #21](https://github.com/killabayte/kurama/issues/21) holds the full commit of each project, the evidence and the state of the release. Use this guide only with a set that the issue calls released.

| Order | Project | Published | Proposed | Why this number |
| --- | --- | --- | --- | --- |
| 1 | Shogun | v1.0.0 | v1.1.0 | A requirements interview. An open question holds a plan before its review |
| 2 | Shinobi | v1.0.0 | v1.1.0 | `coverage` in a brief, the `graph` command and the code path view |
| 3 | Niten | v1.0.0 | v1.1.0 | The reviewer sends back an avoidable package. Snapshots start from the index |
| 4 | Kagami | v1.0.0 | v1.1.0 | The notes of the accepted final review reach the second turn |
| 5 | Kurama | v1.4.0 | v1.5.1 | Existing options, `stop`, the graph tool and one automatic correction |
| 6 | Tengu | v1.0.0 | v1.0.1 | Fixes in how the reviewer is started and in one error text |
| | Omokage | v1.0.0 | stays | Its `main` is the published tag |

The projects had no written rule for numbers. The proposed one: a minor number for a new command, a new field that another project reads or a changed gate, and a patch number for a fix. Kurama 1.5.0 was a state of `main` and has no tag.

You need Python 3.9 or later, Git, Claude Code and Codex 0.145 or later.

## What works with what

These are results with simulated clients. A combination that is not listed is untested.

| Combination | Result |
| --- | --- |
| Kurama 1.4.0 while Shogun, Shinobi, Niten and Kagami move up in this order | Works after each step |
| Kurama 1.5.1 with Shogun, Niten or Kagami 1.0.0 | Works, without what the newer version adds |
| Kurama 1.5.1 with Shinobi 1.0.0 | Delivers. The researcher has no graph tool, and `report.md` does not name the coverage. `existing`, `stop` and the automatic correction work |
| Kurama 1.5.1 without Omokage | Works. `--memory` needs Omokage |

From Codex 0.178 on, Kagami 1.0.0 blocks a check in which the reviewer's client reports a `tool_call` item. Kagami 1.1.0 lets four read-only ones pass.

## Before you switch

1. Start no new run, and let running commands end. Kurama works only while a command runs, so nothing else needs a pause.
2. Run `kurama list` in each worktree that you use. Finish the runs that are in implementation if you can. For every other unfinished run, note `phase`, `plan` and `approval_key` from `status ID`.
3. In the folder with the clones, record the set that works now. Do this once. The file is your way back. Go on only when it lists every clone. Tengu and Omokage are optional:

```sh
record() {  # write previous-set as a whole or not at all
  local r changes head
  test ! -e previous-set || { echo "previous-set exists. Keep it."; return 1; }
  for r in kurama kagami niten shinobi shogun tengu omokage; do
    test -d $r || case $r in tengu|omokage) continue;; esac
    changes=$(git -C $r status --porcelain) && test -z "$changes" && head=$(git -C $r rev-parse HEAD) \
      || { echo "Stopped: $r is missing or has local changes" >&2; return 1; }
    echo "$r $head"
  done > previous-set.new && mv previous-set.new previous-set && cat previous-set
}
record
```

Keep the clones, the worktrees and `KURAMA_HOME` where they are. A run stores the path of its clones, and `--family` applies to new runs only. Copy no run data and no approval: both stay valid.

## Switch

Write the rows of the released set from the issue into `release-set`, one `name commit` per line in the order of the table above. Then:

```sh
use() {  # use FILE: check out its commits in its order, and stop at the first problem
  local r sha
  test "$(grep -oE '^(kurama|kagami|niten|shinobi|shogun) [0-9a-f]{40}$' "$1" | cut -d' ' -f1 | sort | paste -sd' ' -)" \
    = "kagami kurama niten shinobi shogun" || { echo "Stopped: $1 needs one row for each project"; return 1; }
  while read -r r sha || test -n "$r"; do
    test -d "$r" || case $r in tengu|omokage) continue;; esac
    git -C "$r" checkout -q --detach "$sha" && test "$(git -C "$r" rev-parse HEAD)" = "$sha" \
      || { echo "Stopped at $r"; return 1; }
    echo "$r $sha"
  done < "$1"
}
for r in $(awk '{print $1}' previous-set); do git -C $r fetch -q origin --tags || echo "$r: no fetch"; done
use release-set && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

After `Stopped`, start no run. Repair the cause and repeat the last line, or [roll back](#roll-back). `doctor` must say `"ready": true`. It checks that the parts are there, not their versions: the rows that `use` prints are the proof. Installed links point into the clones, so they need no new install.

In each worktree with an unfinished run, `status ID` must show the `phase`, `plan` and `approval_key` that you noted. Then follow its `next`:

| The run stands at | Go on with |
| --- | --- |
| `researched` | `resume ID`, or `stop ID` when an existing option is enough |
| `awaiting_approval` | `approve ID KEY` with the key that you have |
| `ready` | `implement ID` |
| A call without a saved step | `resume ID`. It uses a saved reply. If it says `Interrupted call`, inspect the worktree for partial changes, then `resume ID --retry` |
| A used-up call budget | `resume ID --extend N` |
| `needs_input` | Read the reason. `resume ID --retry` repeats the step. `clarify ID` reads a new message on stdin, ends the approval and starts research again |
| `done` | Nothing. `verify ID` checks it again |

- **Memory.** A run with memory asks for a fresh Omokage check before it goes on. An old or used check never counts.
- **Another snapshot.** Niten 1.1.0 computes a different snapshot in two rare cases: a new Git attribute would convert a tracked file that nobody added again, or `core.trustctime=false` hides an edit that keeps the size and the time of a file. Kurama then stops with `Niten no longer reports complete`. Roll back and finish that run on the previous set.
- **One more call.** After a refused citation, Kurama 1.5.1 makes one more research call by itself. It costs one call unit and one repair. `--max-repairs 0` on a new run switches that off, with every other automatic repair. `SHINOBI_GRAPH=off` leaves the graph tool out.

## Roll back

First, while 1.5.1 is still there:

1. Start no new run, and let running commands end. Do not record the set again: `previous-set` must keep the old commits.
2. Decide every run that waits at `researched` with an existing option: `stop ID`, or `resume ID` to get a plan. 1.4.0 does not show the option, and its `resume` goes straight to a plan.
3. Leave stopped runs stopped. 1.4.0 has no `stop`, and its `retro` calls such a run `incomplete`. It is still not accepted.

Then restore the recorded set, Kurama first, with the `use` function from above:

```sh
use previous-set && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

Check `status ID` and go on with the same table. Approvals, receipts and results of 1.5.1 stay valid in 1.4.0.
