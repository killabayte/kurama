# Improve Kurama

Use `/improve-kurama` when the owner asks, after five deliveries or after a missed approval, stale result, repeated call or broken handoff.

1. **Reconcile.** Read the [ledger](LEDGER.md), [ideas](IDEAS.md), [contracts](../docs/integration.md) and relevant sibling decisions. Finish an open cycle first. Start from a clean current main and run `make test-family`.
2. **Measure.** Read only owner-approved checkpoints and receipts. Never resume real runs. Count repeated calls, blocked handoffs, repairs, approval changes, stale results and unknowns. Keep private details in ignored `improve/private/`. Publish only counts and causes.
3. **Choose one cause.** Reproduce it with simulated clients. Name a control and predict a measurable improvement. Prefer deletion. Plan with Shogun and get independent review and the owner’s go. Record no change when evidence is weak.
4. **Compare.** Use Niten in a separate worktree on `improve/cycle-N-NAME`. Replay the failure and clean control on both revisions. For a change to what the researcher or the lead is told, or to a checkpoint, `improve/replay.py` runs the cases in `improve/cases` live with each checkout, once, under one cap of call units: agree the jobs and the cap before the first run, and record a failed run as it is. Check the approval gate, call count, recovery and acceptance. Run `make test-family` and affected caller suites. Compare code and test lines. Use at most two or three review rounds. Block only on plausible failures. Model quality needs a separately authorized trial.
5. **Record.** Update one idea and append a ledger entry, including failed attempts. Check for private details. Open a pull request only with permission. The owner merges. Coordinate sibling changes separately.
