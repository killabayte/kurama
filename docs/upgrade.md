# Upgrade and roll back

This guide moves the set of Kurama 1.5.1 to the set of 1.6.0. From 1.4.0, follow [the guide of 1.5.1](https://github.com/killabayte/kurama/blob/v1.5.1/docs/upgrade.md) first.

[Issue #41](https://github.com/killabayte/kurama/issues/41) holds the full commit of each project, the evidence and the state of the release. **Use this guide only after the issue calls the set released.** Before that, the tags below may not exist.

| Order | Project | From | To | Why this number |
| --- | --- | --- | --- | --- |
| 1 | Shogun | v1.1.0 | v1.1.1 | Claude Opus 5.6 at `high` by default |
| 2 | Shinobi | v1.1.0 | v1.1.1 | The same default |
| 3 | Niten | v1.1.0 | v1.1.1 | The same default |
| 4 | Kurama | v1.5.1 | v1.6.0 | The same default for new runs. `retro` names the models that ran and splits the wall time |
| | Kagami | v1.1.0 | stays | Its `main` is the published tag |
| | Tengu | v1.0.1 | stays | The same |
| | Omokage | v1.0.0 | stays | The same |

The rule for numbers: a minor number for a new command, a new field that another project reads or a changed gate, and a patch number for a fix or another default.

You need Python 3.9 or later, Git, Claude Code and Codex 0.145 or later.

## What works with what

These are results with simulated clients. A combination that is not listed is untested.

| Combination | Result |
| --- | --- |
| Kurama 1.5.1 with Shogun, Shinobi and Niten 1.1.1 | Works. Kurama asks for its own profile, Opus 5.5 at `xhigh` |
| Kurama 1.6.0 with Shogun, Shinobi and Niten 1.1.0 | Works. Kurama asks for its own profile, Opus 5.6 at `high` |
| Kurama 1.6.0 without Omokage | Works. `--memory` needs Omokage |

## Before you switch

1. Start no new run, and let running commands end. Kurama works only while a command runs, so nothing else needs a pause.
2. Run `kurama list` in each worktree that you use. Finish the runs that are in implementation if you can. For every other unfinished run, note `phase`, `plan` and `approval_key` from `status ID`.
3. In the folder with the clones, record the set that works now in `previous-set-1.5.1`. Do this once. The file is your way back. A `previous-set` from an earlier upgrade holds older commits: leave it alone. Go on only when the new file lists every clone. Tengu and Omokage are optional:

```sh
record() {  # write previous-set-1.5.1 as a whole or not at all
  local r changes head
  test ! -e previous-set-1.5.1 || { echo "previous-set-1.5.1 exists. Keep it."; return 1; }
  for r in kurama kagami niten shinobi shogun tengu omokage; do
    test -d $r || case $r in tengu|omokage) continue;; esac
    changes=$(git -C $r status --porcelain) && test -z "$changes" && head=$(git -C $r rev-parse HEAD) \
      || { echo "Stopped: $r is missing or has local changes" >&2; return 1; }
    echo "$r $head"
  done > previous-set.new && mv previous-set.new previous-set-1.5.1 && cat previous-set-1.5.1
}
record
```

Keep the clones, the worktrees and `KURAMA_HOME` where they are. A run stores the path of its clones, and `--family` applies to new runs only. Copy no run data and no approval: both stay valid.

## Switch

Copy the block "Release set" from the issue into `release-set-1.6.0`, one `name commit` per line in the order of the table above. Then:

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
for r in $(awk '{print $1}' previous-set-1.5.1); do git -C $r fetch -q origin --tags || echo "$r: no fetch"; done
use release-set-1.6.0 && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

After `Stopped`, start no run. Repair the cause and repeat the last line, or [roll back](#roll-back). `doctor` must say `"ready": true`. It checks that the parts are there, not their versions: the rows that `use` prints are the proof. Installed links point into the clones, so they need no new install.

In each worktree with an unfinished run, `status ID` must show the `phase`, `plan` and `approval_key` that you noted. Then follow its `next`:

| The run stands at | Go on with |
| --- | --- |
| `researched` | `resume ID`, or `stop ID` when an existing option is enough and `can_stop` is true |
| `awaiting_approval` | `approve ID KEY` with the key that you have |
| `ready` | `implement ID` |
| A call without a saved step | `resume ID`. It uses a saved reply. If it says `Interrupted call`, inspect the worktree for partial changes, then `resume ID --retry` |
| A used-up call budget | `resume ID --extend N` |
| `needs_input` | Read the reason. When `next` offers it, `resume ID --retry` repeats the step. Otherwise, for example after a requirement conflict, `clarify ID` reads a new message on stdin, ends the approval and starts research again |
| `done` | Nothing. `verify ID` checks it again |
| `stopped` | Nothing. `clarify ID` with a new message on stdin opens it again |

- **Memory.** A run with memory asks for a fresh Omokage check before it goes on. An old or used check never counts.
- **Models.** An unfinished run goes on with the models that it started with. A new run takes the new default, or the file that you pass with `--models`. Kurama 1.6.0 refuses a file that has Shinobi at `xhigh`.
- **Time.** Kurama 1.6.0 logs its commands from the switch on. In `retro ID`, time before that and outside a call is `unattributed`.

## Roll back

Start no new run, and let running commands end. Do not record the set again: `previous-set-1.5.1` must keep the old commits. A copy of `models.json` for `--models` needs Shinobi at `xhigh` again, because 1.5.1 accepts nothing else.

Then restore the recorded set, Kurama first, with the `use` function from above:

```sh
use previous-set-1.5.1 && python3 kurama/kurama.py --version && python3 kurama/kurama.py doctor --local
```

Check `status ID` and go on with the same table. Approvals, receipts and results of 1.6.0 stay valid in 1.5.1, and a run that started in 1.6.0 keeps its models. 1.5.1 writes no log of its commands and shows no split of the time.
