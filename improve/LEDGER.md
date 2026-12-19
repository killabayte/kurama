# Ledger

Append one entry per cycle. Include the date, base, outcome, cause, prediction, evidence, calls and next check. Record a later merge in the next entry.

## Cycle 0 · 2026-12-18 · Family alignment (candidate)

Base ee24fd8. One implementation pass. No private runs read or paid calls. R1–R4, R6–R10 and R14 address contract drift. Prediction — recover matching evidence, stop on a changed result and pass the pinned family suite with fewer lines. [Offline results](research/cycle-0/README.md) support this. No live quality claim.

After five authorized deliveries, count repeated calls, excerpt mismatches, blocked recoveries and approvals after replanning. Check R5, R13 and R15 with the responsible owners.

## Cycle 1 · 2026-12-18 · First live delivery

Base ef5c483 after the merge of Cycle 0 and the family sync. One local run on a disposable repository: add `GET /healthz` with a test. Kagami PASS on all six criteria. 14 of 32 units, about 20 minutes, one Shogun revision. The run stopped twice on the environment and never on code: the Shogun reviewer sandbox (R21) and the Niten lead permissions (R20). `clarify` reran Shinobi and opened a new Shogun run for one extra unit. That follows the design. R17 and R19 closed. Next check: R17 and R18 on the next rejected brief, R15 on a run that replans after a Kagami plan defect.

## Release sync · 2026-12-19 (merged)

Base 0b2f084. Cycle 0 merged as #2 and #3. Later merges: the quick start and `clarify` (#5), no Murakumo names and no `optimize` (#6), no short policy fallback (#7, R7), the Opus `xhigh` defaults (#8) and the Omokage adapter (#10, R22). Cause of this entry: the pre-release review by Fable 5.2 and Astra 6.3. One defect was reproduced with the real `Engine.replan`: a clarification with a quoted `## Background` line stopped replanning. Change: `replan` matches the heading as a whole line; a Kagami receipt always needs Niten's `version` and `result_sha256`, because every pinned Niten reports them; no `Task` in the deny lists (R19); CI checks out Omokage and requires `test_memory`; the quick start says which clones delivery needs. No private runs read, no paid calls. Evidence: `make test` and `make test-family` with the memory test. Next check: as in Cycle 1.

## Run rating · 2026-12-19 (candidate)

Base c1e9e5d, outside a cycle. Issue #13. Cause: Shogun, Shinobi and Kagami each ask the user for a rating from 1 to 5, and their improvement cycles start and stop on these ratings. Kurama called the three helpers and asked for none, so a run that Kurama drove gave these cycles no signal. Change: `rate ID` reads one rating of the whole run on stdin. It screens the text as a user message, then records the rating with Shinobi's `feedback`, in `feedback.md` of the current Shogun run, if the run has a plan, with the outcome of the run, and with Kagami's `feedback` for the newest plan of the run that holds a Kagami report. The skill asks after `done` or when the user gives up a run that has a report (R23). The run state does not change, so a pending Omokage check stays usable. If a later step fails, the earlier files keep their entry, and a second `rate` adds another. The version is 1.3.0, with a release note. R24 adds the `--bare` watch that Shogun and Niten already hold. No private runs read, no paid calls. Evidence: `test_all` refuses a rating of 6 and a text that holds a password, rates a finished run, finds the entry once in each of the three files and passes a later `verify`; `test_research_gap` rates a run that has a new plan after a research gap and finds no Kagami entry in the new plan; `test_conflict` rates a run after `clarify` and a new plan, and Kagami gets the rating for the check before them; `make test-family` (29 tests, with the memory test). Next check: after five Kurama runs, count the runs and the ratings in the three files.
