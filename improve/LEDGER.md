# Ledger

Append one entry per cycle. Include the date, base, outcome, cause, prediction, evidence, calls and next check. Record a later merge in the next entry.

## Cycle 0 · 2026-12-18 · Family alignment (candidate)

Base ee24fd8. One implementation pass. No private runs read or paid calls. R1–R4, R6–R10 and R14 address contract drift. Prediction — recover matching evidence, stop on a changed result and pass the pinned family suite with fewer lines. [Offline results](research/cycle-0/README.md) support this. No live quality claim.

After five authorized deliveries, count repeated calls, excerpt mismatches, blocked recoveries and approvals after replanning. Check R5, R13 and R15 with the responsible owners.

## Cycle 1 · 2026-12-18 · First live delivery

Base ef5c483 after the merge of Cycle 0 and the family sync. One local run on a disposable repository: add `GET /healthz` with a test. Kagami PASS on all six criteria. 14 of 32 units, about 20 minutes, one Shogun revision. The run stopped twice on the environment and never on code: the Shogun reviewer sandbox (R21) and the Niten lead permissions (R20). `clarify` reran Shinobi and opened a new Shogun run for one extra unit. That follows the design. R17 and R19 closed. Next check: R17 and R18 on the next rejected brief, R15 on a run that replans after a Kagami plan defect.

## Release sync · 2026-12-19 (merged)

Base 0b2f084. Cycle 0 merged as #2 and #3. Later merges: the quick start and `clarify` (#5), no Murakumo names and no `optimize` (#6), no short policy fallback (#7, R7), the Opus `xhigh` defaults (#8) and the Omokage adapter (#10, R22). Cause of this entry: the pre-release review by Fable 5.2 and Astra 6.3. One defect was reproduced with the real `Engine.replan`: a clarification with a quoted `## Background` line stopped replanning. Change: `replan` matches the heading as a whole line; a Kagami receipt always needs Niten's `version` and `result_sha256`, because every pinned Niten reports them; no `Task` in the deny lists (R19); CI checks out Omokage and requires `test_memory`; the quick start says which clones delivery needs. No private runs read, no paid calls. Evidence: `make test` and `make test-family` with the memory test. Next check: as in Cycle 1.
