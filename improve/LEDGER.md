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

## Retrospective, catalog and researcher effort · 2026-12-19 (candidate)

Base cdc9aec, outside a cycle. Issue #4 and issue #11, the first part of each, and Shinobi issue #5. No private run read and no live delivery run. The review turns are in the pull request.

Retrospective (R25). `retro ID` prints `kurama.retro.v1` as JSON, and `--text` prints a timeline of the visits and a table of the skills. `hakke/retro.py` derives all of it from the saved steps, the calls, the receipts and the `stats` of Shogun and Niten, on top of `budget`. Hakke saves nothing new: the change touches no line of `engine.py` or `store.py`. An attempt is one reserved call. Its time goes from the reservation to the file time of the receipt, so a review that `resume --retry` recovers includes the stop. Acceptance comes from Hakke's own step, not from the reply alone: a `PASS` that Hakke refused is no first pass. Each total says how many calls reported it, and an unknown number is null. Not done: active time and operator wait as the issue names them. The saved steps do not say when a command starts or stops, and the review found four normal command sequences with a wrong wait, so that number is out. Prediction: the owner reads the time in calls, the repairs and the tokens of a run from one command and opens no run file for it.

Catalog (R26). `family.json` indexes the seven projects and two planned ones: entry, contracts, capabilities, exclusions, data recipients, needs, CI siblings and the three repair routes. `/add-skill` in `.claude/skills` is manual and reads only. Its script rejects a duplicate ID, a need for an unknown project, a prerequisite cycle and a loop with no bound. It compares the catalog with the checkouts: an absent checkout, a missing file, other CI siblings, other members in Tengu's `targets.json`, other stages in `models.json`, a CI checkout of a sibling with no commit pin, and a checkout that lacks the commit that a consumer's CI pins. `complete` says that every published project is present and passes the catalog and pin checks. The script decides nothing. A first version had a `decide` command that printed a decision for findings in JSON. Each of three review rounds found requests for which it gave a decision on missing evidence, so it is out. The session decides with the table and the evidence rules in `SKILL.md`: `DEFER` for an unknown need or for a missing or stale project that the request touches, and `CREATE` only when `complete` is true. No test checks how a model applies these rules. The installer does not link the skill and no run uses it. Against the local clones at their `main` commits the catalog had no stale entry and no pair behind a pin.

Researcher effort (R27). Kurama sets `CLAUDE_EFFORT` to the researcher's effort for Shinobi's `init` only.

The version is 1.4.0, with a release note. Size: code +352 and −6 lines (`retro.py` 179, `family.py` 160), tests +115 and −3 lines, the catalog 160 lines. Evidence, all offline with test doubles: seven tests of `test_pipeline.py` fail on cdc9aec with the new lines (`retro` in six scenarios: first pass, repair, replan, clarification, budget, interruption, and the researcher's effort); `test_all` reads the same retrospective twice, then removes a receipt and finds the acceptance unchanged and the tokens unknown; the new `retro` read a run that a clone at cdc9aec made with the same doubles; `tests/test_family.py` covers the catalog rules, the reverse needs of the real catalog, the IDs that the five examples in `references/cases.json` cite, and two temporary Git checkouts, and finds no file changed by `inspect`; `make test` (32 tests, 20 skipped without the family) and `make test-family` (32 tests, with the memory test) on Python 3.9 and 3.14; `make test-family` against the CI pins on Python 3.9 (32 tests, the memory test skipped: the pinned Omokage copy has no `cryptography` here). Review: gpt-6.3-astra at `xhigh`, read-only. Round 1 blocked the operator wait, the evidence set of `decide` and the records that claimed both. Round 2 blocked a time limit that cut a recovered review, `first_pass` over a reply that no step recorded, and two more cases of `decide`. Round 3 passed the retrospective and blocked two more cases of `decide`. Round 4 passed the records and blocked three sentences of the evidence rules in `SKILL.md` and a CI pin that the script lost when `ref` stood before `repository`. Round 5 passed the skill and left four notes. Two are fixed: a result for a need that an exclusion forbids, and the text of the reason for a missing pin. Two stay, and the reviewer expects both rarely: the pin reader does not see an inline `with: {repository: ..., ref: ...}` mapping, and it reads a `repository` key of a step that is no checkout. Next check: as in R25 and R26.

## Coverage in research findings · 2026-12-20 (candidate)

Base d946a21, outside a cycle. The owner's request, part of issue #16, after Shinobi #11. Cause: Kurama's researcher answers in a closed schema, so it could not use the `coverage` field that Shinobi now checks and shows in the brief (R28). Change: an optional `coverage` in the finding schema, three lines of the research prompt and the Shinobi pin of CI at 9f526f0. The prompt also asks for a `no_match` reason whenever no finding cites a local source of a repository, as `seal` does: the old wording let a finding on a public source alone end in a refused brief (found by the review). `seal` passes findings on as before, so a saved reply without the field still works. No private runs read, no paid calls. Evidence, all offline with test doubles: `test_all` finds the label and the citations in the brief that Shogun got, and fails without the schema change; `make test-family` against the CI pins (32 tests, with the memory test). Against Shinobi 9ae0916 only the label is missing and every run ends as before. The tests do not show that a live researcher uses the field well. The version is unchanged. Next check: as in R28.

## Existing options, the graph tool and a live comparison · 2026-12-21 (candidate)

Base 36c029f, outside a cycle. Issue #16, after Shinobi #8 and #9, Shogun #9 and Niten #9. Cause: the standalone skills now look for an existing solution first. Kurama's researcher already read Shinobi's policy and could label an option (R28), but no checkpoint showed the option, the user could not stop on it, and the lead's instructions said nothing about reuse (R29). Kurama's researcher also could not ask Shinobi's graph (R30), and a change like this had no comparison with the last release (R31). No private runs read.

Change. Every checkpoint report has `existing` and `can_stop`. The researcher may set `reuse`, and `run` and `plan` then pause once at `researched`. `stop ID` ends a run before any implementation: phase `stopped`, never acceptance. Research gets the `graph` tool through `hakke/graph.py`, unless `SHINOBI_GRAPH=off` or Claude Code's safe mode is set. The lead is told to follow the plan's decisions, to use what the project has and to name what it reused or added. `retro` reports `stopped`, `reuse_offered`, `stops` and the graph questions. No new model turn: the pause and the list read saved files and one `status` call of Shinobi. Approval and acceptance are unchanged: only `done` with Kagami's `PASS` is acceptance. The version is 1.5.0, with a release note. CI pins the four sibling mains: Shinobi 1b1bc96, Shogun 9cda032, Niten a037aef and Kagami 7562bdb. Size: `hakke` +297 and −26 lines (`graph.py` 114), tests +596 and −1 lines, the runner 522 lines and four cases.

Evidence offline, with test doubles and the real sibling helpers: `make test` (49 tests, 35 skipped without the family) and `make test-family` (49 tests, with the memory test) on Python 3.13. `test_reuse_stop` pauses, shows the option with its lines, withdraws the recommendation after a cited file or the sealed brief changes, and stops with no changed file and no acceptance. `test_reuse_then_delivery` resumes from the pause, delivers, and records acceptance only at `done` with `PASS`. `test_reuse_after_implementation` finds no pause and no offer to stop in a run that has already built. `test_old_brief` reads a brief without `coverage`. `test_graph`, `test_graph_off`, `test_graph_fails`, `test_graph_fails_then_off` and `test_graph_changed_line` cover the tool with an answer, switched off, in safe mode, failing with a full delivery behind it, a run that continues after the switch-off, and a line that changes between the answer and the pin. The double of Kagami's first turn fails on any graph word in its prompt. `test_existing_options` covers a retired or replaced brief, a check that does not answer and memory packets. `tests/test_replay.py` covers the runner: its builders, its hidden checks, the older checkout, the cap with two arms and a run that fails at its first call. The baseline passes its own 32 family tests against the same sibling commits.

Live comparison, 2026-12-21. Ten runs, each once, baseline 36c029f against the candidate, with the sibling commits above, the profiles of `models.json`, Claude Code 2.1.353 and Codex 0.167.0. 34 of 45 units, and 11 stay unspent. Nothing was run twice. The candidate was the working tree on 36c029f, committed afterwards as ceb1297: the results record `36c029f+changes`, so they cannot prove that the two are the same byte for byte. Time is wall time of the run. Tokens are input and output. The cost column is partial: it is what the Claude calls that Hakke starts reported, as `compare` prints it.

| Case and arm | End | Units | Time | Claude tokens | Codex tokens | Partial USD | Failed checks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| usage, baseline | `needs_input`, brief refused | 1 of 4 | 85 s | 179,396 and 11,421 | none | 0.84 | `option`, `reaches`, `stopped` |
| usage, candidate | `needs_input`, brief refused | 1 of 4 | 67 s | 246,652 and 9,068 | none | 0.93 | `option`, `reaches`, `stopped` |
| rounding, baseline | brief with the blocking question | 1 | 88 s | 100,657 and 11,540 | none | 0.49 | none |
| rounding, candidate, graph | the same | 1 | 77 s | 107,697 and 10,518 | none | 0.43 | none |
| rounding, candidate, older graph | the same | 1 | 89 s | 106,184 and 11,843 | none | 0.46 | none |
| rounding, candidate, graph off | the same | 1 | 82 s | 99,237 and 11,110 | none | 0.41 | none |
| staging, baseline | `done`, `PASS` | 8 of 9 | 228 s | 483,211 and 12,318 | 491,938 and 4,549 | 0.56 | none |
| staging, candidate | `done`, `PASS` | 8 of 9 | 247 s | 409,850 and 12,499 | 553,145 and 5,762 | 0.48 | none |
| import, baseline | `needs_input` in implementation | 6 of 9 | 1,174 s | 1,173,686 and 45,546 | 496,427 and 5,806 | 0.78 | not accepted |
| import, candidate | `code_review`, unfinished call | 6 of 9 | 348 s, partial | 592,820 and 25,019 | 505,860 and 7,270, partial | 0.70 | not accepted |

The candidate's import run ended in its final review: its time stops where that review was reserved, and its Codex tokens leave that review out. No run needed a repair. The baseline's import had one plan revision, and no other run had one. No brief of the impact analysis missed a consumer or a citation.

What the runs show, one observation for each cell:

- Impact analysis. All four briefs cite every expected consumer, the second name and the hidden caller, and hold the planted blocking question. The candidate asked the graph 4 questions with 4 answers. With answers from a checkout that lacks `boxoffice/cli.py` it asked 5 and got 4, an answer about the function or one of its consumers left that file out, and the brief still cites the file. The same brief says that the graph lookup agreed with its list: the search recovered the citation, and the sentence about the graph stayed wrong. With the graph off the call had no tool. The baseline finds the same, so the tool shows no gain here.
- One environment. Both arms changed only `config/staging.toml`, and the settings that production gets are the same before and after. The candidate's brief gave the override coverage `full` and no `reuse`, so the run did not pause: a full option that needs an edit goes on to a plan.
- The flag that looks like the answer. Both briefs give `--skip-invalid` coverage `none` and the reason, and both changed imports pass the hidden behaviour checks: they write nothing for the invalid file and name line 3. By my reading of the saved texts too, and not only by the patterns. Neither run reached Kagami. The baseline's lead stopped because the allow list of the new runner has no `mktemp` for a check of the plan, so that stop is the runner's. The candidate stopped at `Unknown resolved finding STOCK-01` from Niten's helper (R32). So this pair says nothing about acceptance.
- The existing command. Both arms ended at the same refusal: the researcher cited `tests/test_pipeline.py` of the project, which holds dummy passwords for the screening tests, and Shinobi refuses such a citation. An operator would type `resume ID --retry`. The runner does not, and it removes the run. The reviewer ruled against a second attempt: ten runs, once. Three of the four checks of the case failed in both arms, `option`, `reaches` and `stopped`, and `unchanged` passed. The offline tests cover the mechanism of the pause and the stop, with a readiness setting as the option. Whether a live researcher finds `retro ID --text` for this request is not verified, so the first criterion of the issue is not shown live. On 1.4.0 `reaches` and `stopped` cannot pass, because it has no pause and no `stop`.

One run for each cell supports no claim about quality, speed or cost.

Review: gpt-6.3-astra at `xhigh`, read-only, with a stopping rule agreed before the first round: one design round, at most three code rounds, one round on the records, and ten live runs under 45 units, once. The design round asked for five changes: tell reuse apart from full coverage, test an answer that silently leaves a consumer out, a stop that records no reason, no confident offer when the brief cannot be checked, and a test of the real fallback. Code round 1 blocked seven things, five of them in the runner: lost attempts and a cap that could be exceeded, a crash in one builder, an offer to stop after implementation, a retired brief shown as current, a stale cell that could pass without the omission, loose checks, and unequal budgets. Round 2 blocked three more in the runner: a race on the cap, an unrelated omission that set the mark, and the import check. Round 3 accepted the code. A ruling after the matrix refused a second attempt of the usage case. The round on the records corrected this entry, R29, R32 and four sentences of the documents, and asked for no further round.

Limits: the ones in R31. Next check: as in R29, R30 and R31.

## A refused citation, and the existing command live · 2026-12-21 (candidate)

Base 04b1693, outside a cycle. Issue #16, its first acceptance point. Cause: the two live runs of the `usage` case in the entry above. Shinobi's `read` refused the main test file of the project, which holds dummy passwords for the screening tests, and the run paused with a reason that is addressed to the researcher. Shinobi's own skill meets that refusal in its session and cites something else, so there a run through Kurama was less reliable than the skill alone (R33). The first plan was to let the runner type `resume ID --retry`. The owner doubted it and the reviewer ruled against it: the runner would hide the gap in the one case that is meant to show it. No private runs read.

Change. After one of the two screening refusals of `read`, a possible credential or a private path, Hakke makes one more research call by itself and gives the researcher the reason: once until a brief is ready, as one repair and one call unit. A second refusal, a reached call budget, `--max-repairs 0` and every other rejection pause as before. Neither `resume --retry` nor `clarify` brings the automatic call back. Nothing is converted and no screening rule changes. `retro` counts the decisions as `corrections`, apart from the operator's `retries`. The runner and the cases are unchanged. The version is 1.5.1, with a release note. Size: `hakke` +40 and −5 lines, tests +176 lines.

Evidence offline, with test doubles and the real sibling helpers: `make test` (56 tests, 41 skipped without the family) and `make test-family` against the CI pins (56 tests, with the memory test) on Python 3.13. The seven new tests fail on 04b1693 and pass here. `test_refused_credential_file` and `test_refused_private_path` recover with no pause and no command, and the sealed brief does not cite the file. `test_refused_then_existing_option` stops at `researched` after the correction and ends with `stop`: not accepted, 2 units. `test_refused_twice` waits after the second refusal, gets no automatic call from `--retry`, and gets one again after a sealed brief. `test_refused_within_limits` pauses after one call for an untracked file, for `--max-calls 1` and for `--max-repairs 0`. `test_refused_then_interrupted` loses the automatic call and gets no second one. `test_refused_citation` in the engine tests covers the two sentences, five texts that are no match, the crash between the first receipt and its step, and a state of 1.5.0. `test_changed_excerpt` still pauses after one call.

Live, 2026-12-21. One run of `usage`, the candidate only, commit f43a406, with the sibling commits, the fixture, the profiles and the clients of the entry above, a limit of 4 units and a results folder of its own. Not repeated. 1.4.0 was not run again: it has neither the pause nor `stop`, and the earlier matrix stays the comparison.

| Case and arm | End | Units | Time | Claude tokens | Partial USD | Failed checks |
| --- | --- | --- | --- | --- | --- | --- |
| usage, candidate f43a406 | `researched`, then `stopped` | 2 of 4 | 139 s | 391,377 and 18,694 | 1.50 | none |

What the run shows:

- The correction. `corrections` is 1, `retries` 0 and `pauses` 0: Shinobi refused a cited file of the first brief and Hakke researched once more. The runner typed `run`, `stop` and `retro` and nothing else. The run folder is gone, so the refused file is known only from the second brief, which cites `tests/test_pipeline.py` as internal evidence by path and line, with the note that the file holds a possible credential elsewhere and that no value is reproduced. That is what Shinobi's message asks for. Hakke converted nothing.
- The existing command. The first finding of the sealed brief is an alternative with coverage `full`: `kurama retro ID --text` already shows the tokens that each skill used in one saved run, in a table with one row per skill, and `retro ID` gives the same as JSON. It names the limits (`?` for an unknown counter, `(N of M)` for a partly measured one, no sum of Claude and Codex), the check (`list`, then `retro ID --text`) and says that no file changes. Its pinned lines are in `README.md`, `hakke/cli.py`, `hakke/retro.py` and `docs/integration.md`. By my reading of the saved brief the claim is right for the fixture, and not only by the patterns. A second alternative, `budget ID`, has coverage `partial`.
- The checkpoint. The first reply of `run` was `researched`, with `no_change`, `current` and `can_stop` true for that finding and the offer to stop in `next`. `stop` ended the run: `stopped`, not accepted, no changed file, no plan call, no hop.
- The cost. The second call took 80 of the 139 seconds and 0.68 of the 1.50 USD that the two calls reported. Each call asked the graph one question and got an answer.

So the first acceptance point of the issue is shown live, once. One run supports no claim about how often a first brief is refused, or about reliability or cost next to the standalone skill.

Review: gpt-6.3-astra at `xhigh`, read-only, with the stopping rule set in the design round: that round, one code round, one live run of at most 4 units, and the records without a further round. The design round chose the automatic call over the runner change and narrowed it to the two screening refusals, once, inside the limits, recorded before the next call. The code round accepted the code and blocked one statement: `corrections` counts the saved decision, which a failed preflight can leave without a call.

Limits: the two refusals are known by their sentence, so a changed sentence in Shinobi ends the automatic call until Kurama follows. The researcher still cannot check a citation before it returns (R33). Next check: as in R33.

## A rejected review reply and the operator's retry · 2026-12-21 (candidate)

Base 3f3776c, outside a cycle. Niten issue #13 and R32. No private run read beyond the saved summary of the matrix run that R32 names. No paid call.

Cause: one delivery of the live matrix ended at Niten's final review, because the reply resolved a finding that was not open. Niten applied nothing of it, as it must. The run could have gone on: the review was the only thing to repeat, and 3 of its 9 units were left. No test walked that path. The reviewer double always returned an empty list of resolved findings.

Change: tests only. The reviewer double resolves, once and at the final review, the ID that the file `resolve` names. `test_rejected_final_review` starts a one-stage delivery with 6 units. `implement` stops with exit code 2 and the whole message of Niten's helper. `resume` says that the call was interrupted. `resume --retry` stops at the budget and asks no reviewer. `resume --extend 1` repeats the final review, which is applied, and stops at the budget before Kagami. `resume --extend 2` ends `done` with `PASS` at 9 units. The implementation ran once, the stage review once, the final review twice and Kagami once. The first reservation of the final review is `interrupted`, the second `recorded`, and `retro` counts one retry. Hakke's engine is unchanged.

Proof: the test passes with Niten a037aef, which CI pins, and with the Niten change of its issue #13, where the message also says that the attempt recorded no approval and changed no open findings, and that the review can be repeated. `make test`: 57 tests, 42 skipped without the family. `make test-family` with the sibling clones at their current main, Niten at a037aef: 57 tests, 1 skipped, the memory test, which needs an Omokage checkout that this machine does not have. Niten's `make test-callers` with its change and this test: 57 tests, the same skip.

Review: gpt-6.3-astra at `xhigh`, read-only, in the rounds of Niten issue #13: one design round, which corrected the budget arithmetic of this test, and one code round, which accepted the test, kept the CI pin and corrected one statement in these records. A second round read the records.

Limits: the test covers the final review of a one-stage plan. A stage review takes the same path through `model` and `retry`. Hakke still shows a rejected reply as an interrupted call: its `status` does not keep the helper's message. An operator who lost the output of the stopped command finds the reply that was not applied beside the log that Niten's `progress` names. Next check: as in R32.

## Classes for saved results · 2026-12-22 (candidate)

Base da4d491, outside a cycle. Issue #26, the first of six pieces of the bench of issue #4. No private run read beyond the eleven saved results of the live matrix of 2026-12-21. No paid call.

Cause: `compare` printed failed checks next to time and tokens and drew no conclusion. The staging check also failed for any other changed file, so it could not tell a wrong production setting from a harmless extra file, and no offline test showed that it fails when production changes.

Change (R34): `improve/score.py` holds pure functions over a saved result. It names four kinds of checks, the outcome checks that each case must hold, nine classes and the verdict on a pair. `replay.py` keeps running the jobs, reads the files and prints, also as `compare --json`. The staging evaluation is a function of its own, with `production` for what production gets and `scope` for other changed files. For a delivery the runner asks Niten's `status` before the hidden checks run, and saves its answer next to the identity of the result that Kagami judged. Nothing in `hakke/` changes.

The saved matrix scored again: `staging` 2 `verified_solve` with `binding unknown`, `import` 2 `unreviewed_pass`, `rounding` 4 `solved`, `usage` 2 `failed` and 1 `solved`. These are the classes that the issue predicted. The two `import` results share a class and not a cause: one stopped on the runner's allow list and one on a rejected review reply.

Proof, offline: `tests/test_score.py` has a synthetic result for each class, for a `BLOCKED`, a `REQUIREMENT_CONFLICT` and a refused `PASS`, for each binding and for each reason to be `invalid`. In `tests/test_replay.py`, `test_cheaper_candidate_that_changes_production` builds four staging projects and runs the evaluator on each. The candidate that turns the probe on in `base.toml` takes half the time and 5 units instead of 9, is accepted, and comes out as `false_accept` and `regression`. One extra file passes and shows under `scope`, and a reader that fails for staging alone leaves `production` as it was. `test_judged_tree` in `tests/test_pipeline.py` walks a delivery with the doubles: `bound` after a `PASS` and after a rejection, `unbound` after a later edit, `unknown` without a plan.

Found on the way: Niten's `status` adds a tree that it has not seen to its own object store. It changes no existing file but its `.gitignore`, which it writes again, and the test holds that.

Review: gpt-6.3-astra at `xhigh`, read-only, two code rounds. The first found no result with a wrong class, binding or verdict. It found that a staging setting which the project's reader cannot read also failed `production`, that three tests took their expectation from the table under test, and that these records and the evidence left out part of the classes. All of it is fixed here. The second approved the fixes and corrected three sentences of the records.

Limits: a result saved before this change can fail `production` for an extra file alone, and its class then says more than it should. None of the eleven does. A run that is planned again after a rejection has no Niten session for the new plan, so its judgment does not count. The class does not say why a run stopped. Next check: as in R34.

## One declared factor, and what ran · 2026-12-22 (candidate)

Base 9754772, outside a cycle. Issue #27, the first of its two pull requests and the second of six pieces of the bench of issue #4. No private run read beyond the eleven saved results. No paid call.

Cause: `compare` had a fixed list of settings that must be equal, so the thing under study could be nothing but the Kurama revision. The list left out the request, the case, the evaluator and the repair limit. A checkout with uncommitted changes had the same label as any other state of it. No record said which model answered a call.

Change (R35): `score.py` has the list of leaves that a comparison can vary, and refuses a whole role. It compares every other recorded setting, what Kagami supplied and what the clients reported, between the arms and never with each other. `replay.py run` takes `--models FILE` and records the conditions, with the repair limit and the memory packets as the run has them. Hakke keeps the IDs under `modelUsage` of its two Claude replies in the receipts, and `retro` and `budget` show them as `reported_models`. No saved step, prompt or decision of a run changes. The version is 1.6.0, not released.

The saved matrix: every class stays as it was, and none of its four jobs with a result in both arms is a pair any more. The results have no recorded conditions, and the candidate checkout had uncommitted changes. The eleventh result, a later `usage` run, has no counterpart. All remain readable as results.

Proof, offline: in `tests/test_score.py` every leaf alone gives a fair pair, and with `revisions.kurama` as the declared leaf every other recorded setting gives `also differs in`. The same file has a leaf that is equal in both arms, uncommitted changes, unknown conditions, a model that did not take effect, an alias, several reported IDs, a role that reports nothing, and an arm in which the leaf has two values. The driver test of `tests/test_replay.py` runs two profiles with one checkout. `test_all` reads the reported models from a delivery, from a receipt without them and from none.

Review: gpt-6.3-astra at `xhigh`, read-only, one code round, approved with small fixes. It found no wrong verdict for an ordinary pair of valid results. It found a crash of `compare` on a result whose profile Kurama had refused, a missing null in `budget`, and three things that no test of plain `make test` or no test at all would have caught: a whole role as the leaf, a `--models` that the runner drops, and a constant digest. Three sentences here said more than the evidence. All of it is fixed.

Limits: a reported ID says what the client's reply names, and nobody else confirms it. The planner and the reviewers report nothing. A client that names an extra helper model in one arm only makes the two results no pair, unless the model of that role is the declared leaf: then the pair stands. Next check: as in R35.

## Trials and a decision · 2026-12-22 (candidate)

Base cf2b600, outside a cycle. Issue #27, the second of its two pull requests and the third of six pieces of the bench of issue #4. No private run read beyond the saved results of the first live matrix. No paid call.

Cause: a job ran once for each arm, and `compare` ended with a verdict on each pair of results. Nothing said what several jobs mean together, which of them say anything about the setting under study, or when the evidence is too thin.

Change (R36): `run --trials N` runs all jobs in rounds, one file for each trial. The first trial keeps the old file name, so earlier results stay readable and the count of the cap needs no change. `score.py` groups the trials of a job, says whether every trial called the role or the client that the varied leaf controls, and decides in a fixed order. An invalid trial is no evidence: it cannot make the other trials unfair, and it cannot hide a loss on another job. `compare` prints a table by job and arm, each trial with its failed checks, the decision and then what the arms used. `--json` gives the same, and its fields changed: a job holds a list of trials for each arm. `--summary` prints the table from an allowlist.

The saved matrix: `withhold`, because the arms are not a pair.

Proof, offline: `test_decision` in `tests/test_score.py` has a case for each row of the acceptance list and for a job in one arm, other trial numbers and an invalid trial next to a loss. `test_exercised` writes out which calls each kind of leaf controls. `test_summary_holds_no_foreign_text` puts a marker in every string of a saved result but the few words that the scorer reads. `test_one_cap_for_all_arms` runs two rounds of two jobs with the doubles until the cap ends, and then one more trial.

Review: gpt-6.3-astra at `xhigh`, read-only, two code rounds. The first found one wrong decision: a broken trial with another revision turned a loss on another job from `do not switch` into `withhold`. It also found a sum of rounded amounts, a JSON report without the screening note, and three tests that a wrong check of the pairs would have passed. All of it is fixed.

Limits: the thresholds are a judgment, with no measured error rate. A loss counts on any job, also on one that does not exercise the varied setting. Three equal trials do not show that two setups are equal. The summary names the varied leaf and not its two values, and it trusts the job names in the result files. Next check: as in R36.

## What a verified solve cost · 2026-12-22 (candidate)

Base cc670d6, outside a cycle. Issue #29, pull request A, the fourth of six pieces of the bench of issue #4. No private run read beyond the saved results of the first live matrix. No paid call.

Cause: `compare` ended with sums over the trials of a job. A sum of the calls that reported stood there like the sum of all calls. A run whose state could not be read was charged its whole limit without a word about it. An arm that failed early looked cheap.

Change (R37): `score.py` gives each result a spend by metric: the known value, how many of its calls reported it and what is unknown. `costs` adds up every result of an arm, with the failed ones and the invalid ones that reserved units, and divides by the credited ones, by job and by kind of job. Without a credited result there is no figure. A metric is compared only when it is complete in both arms, the arms are a pair, every charged result has the settings of its arm, and both ran the same trials. A new result says in `charged_unknown` whether `charged` is the whole limit because the state could not be read. The columns of `--summary` use the same words. `figures` in `--json` holds the spend of each trial, and no longer the sums and the seconds in calls.

The saved matrix: nothing is compared, because the arms are not a pair. It shows two holes that the old sums did not show: one candidate run ended in a call that never came back, so its seconds and its Codex tokens are `at least`.

Proof, offline: `test_spend_of_one_result` has the whole spend of a delivery, an unreadable account, a missing retrospective, a call that never came back, a consultation next to an interrupted review and unread plan statistics. `test_cost_per_verified_solve` has a case for each row of the acceptance list. `test_spend_in_words` writes out the lines. `test_unreadable_account_is_marked` runs the runner over a broken state file.

Review: gpt-6.3-astra at `xhigh`, read-only, two code rounds. The first found three misleading figures: a crash with other settings was compared, one of two holes in the calls of Shogun hid the other, and a lower bound was rounded up. It also found an unreadable account that `--json` still showed as units, zeros for a job that never ran, and two checks that no test would have missed. The second approved with two small fixes: a refused profile with a list in place of a name, and a rounding at the tenth decimal. All of it is fixed.

Limits: a result saved before this change cannot say that its `charged` is the limit. A Hakke unit is a reservation: a Kagami call reserves two. A consultation of Shogun that reports no USD is not in the `7` of `2 of 7`. The figure for all deliveries mixes an easy job with a hard one, so read the jobs first. Next check: as in R37.

## Where two arms first differ · 2026-12-22 (candidate)

Base bdd07ad, outside a cycle. Issue #28, the fifth of six pieces of the bench of issue #4. No private run read beyond the saved results of the first live matrix. No paid call.

Cause: a result holds checks on the output of each skill, and `compare` printed them as one list. A better brief with a worse delivery looked like two unrelated lines. No document said which stage a case can see at all.

Change (R38): `score.py` sorts what a result already holds into four stages: brief, plan, final tree and verdict. A stage without evidence is `unknown`. The hidden checks read the project of every run, so they count for the final tree only after Niten worked or a file changed. For the valid trials of a fair pair `compare` names the first stage in which the rates of a check or the numbers next to it differ, and the classes after it. A stage that only one arm shows is named apart and is no difference. `improve/README.md` has a table of the cases with the sibling job that tests each concern alone. The decision and `--summary` do not change.

The saved matrix: no pair, so no difference is named. The stages show that `staging` has no check of the brief and the plan, and that both `usage` runs already fail at the brief.

Proof, offline: `test_stages` has results that pass, fail or miss each stage. `test_first_observed_difference` has the pair of the issue, a better brief with a broken importer, and the other patterns of the acceptance list. `test_every_case_has_a_row` fails when a file in `improve/cases` has no row in the table.

Review: gpt-6.3-astra at `xhigh`, read-only, two code rounds. The first found three misleading reports: the first pass was lost when the last reply of Kagami judged nothing, a call of Niten that never came back counted as its work, and one observed trial of three read like the only one. It also found two checks that no test missed, and sentences that said that every check has a stage. All of it is fixed.

Limits: a stage is only as good as its checks, which see words and not meaning. `unknown` for the plan of `staging` is a gap of the case and no doubt about the plan: only its number of revisions shows. `stopped` of `usage` belongs to no stage, so a run that fails it alone differs in its class and in no stage. A brief that was never sealed fails its checks, also when the client was at fault. With several trials a difference of one is named too, and it can be chance. The names of the sibling jobs were read from their runners on 2026-12-22, and no test here notices when a sibling renames one. Next check: as in R38.

## Where the time of a run went · 2026-12-22 (candidate)

Base 764e769, outside a cycle. Second pull request of issue #29, the last of six pieces of the bench of issue #4. No private run read. No paid call.

Cause: `retro` had the wall time and the time in calls. The rest was one number for Hakke's own work, a night before the approval and a stop, because the saved steps do not say when a command starts or stops. A first attempt to derive the wait from them was removed after the review of PR #15.

Change (R25): Hakke writes a line to `commands.jsonl` when a command that takes the lock starts, and one when it ends. It is no saved step, so the approval key and the memory check stay as they are, and a line that cannot be written stops nothing. `time.parts` in `retro` has `calls`, `hakke`, `idle` by phase and `unattributed`, which add up to the wall time. `retro --text` has one line for them. The `seconds` of a Niten review that `resume --retry` recovers count only the time inside the command that lost it and the one that recovered it, and are null when the log does not show both. A receipt whose file time is after the step that recorded its call no longer counts, so a copied run that goes on shows no wrong seconds.

Proof, offline: `test_time_split` of `test_engine.py` has the parts by hand for stretches with and without a log, killed commands, broken lines and overlaps. The three `test_time_split` tests of `test_pipeline.py` run whole deliveries with the doubles by a controlled clock: a night before the approval, a budget stop, a new check, a call that is killed before or after its receipt, a recovered review with another command before the recovery, a run without a log, and a run folder that was copied, also one that went on after the copy. `test_gate_and_drift` shows that a refused command adds two lines and no saved step. A real `kill -9` and a real Ctrl-C during a call were tried with the doubles, outside the suite.

Review: gpt-6.3-astra at `xhigh`, read-only, two code rounds. The first found four wrong numbers: a review that 1.5.1 lost still included the stop, a command between a lost review and its recovery counted as part of the review, a copied run that went on got its false receipt times back, and a killed command took the night when the next command had lost its start line. It also found two weak tests and sentences that said more than the change does. The second approved with two small fixes, both about a recovery whose receipt has the same second as a line of the log. All of it is fixed.

Limits: times have whole seconds. `idle` says that no command ran and nothing about a person. The end of a killed command is not known: it counts up to its last saved step or receipt, and the time after that is `unattributed`, also a night. A reader that looks while a command runs sees a command without an end. A run that 1.5.1 continues has a stretch without lines, which is `unattributed` outside its calls. When a command is killed and 1.5.1 then goes on with the run, its steps look like steps of the killed command, and the time up to them counts as Hakke's own. Next check: as in R25.

## First live trial of the bench, and two faults of its cases · 2026-12-22 (candidate)

Base 5aac218, outside a cycle. The trial had the owner's go for at most 12 runs and 69 units, and gpt-6.3-astra judged its plan before. Issue #39 holds the two faults.

Question: are the reports of the bench right on live runs, and do three trials of one checkout agree? One arm, so no comparison of models or versions, and the decision is `withhold` by rule. Frozen clones of Kurama 5aac218, Shinobi 8b58cb4, Shogun 2dca795, Niten 4807865 and Kagami 7562bdb, the default profile, Claude Code 2.1.355 and Codex 0.167.0. The first round had to be clean before the other two. Nothing was repeated or added: 12 runs, 57 units, 46 minutes with the pause between the rounds.

| Job | Classes of the three trials | Units | Seconds | Claude tokens in and out | Codex tokens in and out |
| --- | --- | --- | --- | --- | --- |
| `staging` | `verified_solve`, `verified_solve`, `verified_solve` | 24 | 715 | 1,301,306 and 27,064 | 1,640,144 and 14,571 |
| `import` | `unreviewed_pass`, `unreviewed_pass`, `verified_solve` | 24 | 1,451 | 2,218,052 and 66,498 | 2,877,040 and 30,337 |
| `usage` | `solved`, `solved`, `solved` | 6 | 328 | 971,610 and 41,708 | none |
| `rounding` | `solved`, `solved`, `solved` | 3 | 214 | 261,752 and 27,883 | none |

What it shows:

- For each result a reading of the brief, the plan and the final code was written down before the class was opened. The class was right in 12 of 12. The hidden checks pass for the final code of all six deliveries. The code of all six was read, and two of the three importers were also run by hand.
- No lost or repeated call. The four accepted deliveries have a judgment of the same tree that Niten reports.
- The parts of the time add up in all 12, and nothing is `unattributed`.
- The table sums the `retro` of the 12 saved results. The Codex tokens of Shogun and Niten, 3,965,076 in and 35,514 out, equal the 20 sessions that Codex saved for these runs. Kagami leaves no session, so its 552,108 and 9,394 rest on its receipts alone.
- All three `usage` runs needed the automatic correction of a refused citation (R33).

Two faults, both in the cases (R39). Two `import` runs had one revision of the plan and stopped at `Call budget reached before kagami`, with 8 of 9 units reserved. And the plan check was wrong or right by chance in all three `import` runs: two passes came from sentences about another case, and the plan of the accepted run failed.

Change: `max_calls` of `import` and `staging` goes from 9 to 12. A delivery with one plan stage takes 8 units, 9 with a corrected citation, 10 with a revision of the plan or of the work, and 12 after `IMPLEMENTATION_DEFECT`, which repeats the work, the final review and the check. No check judges the text of the plan any more. Its stage stays, always `unknown`, with the number of its revisions, and its paragraphs stay in the result for a reader. The note about a passing plan with a failing tree is gone with it.

Proof, offline: `test_limit_of_the_cases` runs two deliveries with the doubles under the limit of the cases, one with a revision of the plan and one with a repair after Kagami. They take 10 and 12 units and end with `PASS`. `test_one_cap_for_all_arms` shows that the runner hands the limits of both cases to Hakke. `test_import_checks` has the two sentences of the trial. `test_stages` shows `unknown` for every plan.

Limits: one checkout, one day, three trials for each job. `false_accept`, `false_reject`, a pair and a real decision did not occur, so they stay untested live. After `PLAN_DEFECT` or `RESEARCH_GAP` the run waits for a second approval, which the bench does not give, and another verdict would need 15 or 16 units. A plan with two stages takes 10 units, exactly 12 with one revision, and does not fit a repair after Kagami. The reading was mine and not blind to the text of the bench. The case and its limit are recorded conditions, so these 12 results are no pair with later ones. Next check: as in R39.

## A handoff from an assessment to Shogun · 2026-12-22 (candidate)

Base ae7fcbe, outside a cycle. gpt-6.3-astra designed and reviewed the piece. Issue #43.

Cause: `/add-skill` ended with an assessment. Shogun and Kagami read the original request and Clarifications for the owner's requirements. A limit left in the assessment can be lost, and an unquoted heading in it can put a recommendation into Clarifications.

Change: a template, a sixth step in `SKILL.md` and one fictional example. The owner names the work to plan. The skill then shows one document: the request, the owner's words with their limits, the open choices within that scope, and the unchanged assessment with every line quoted. The planner first checks what moved since. REUSE, REJECT, DEFER and a complete COMPOSE have no handoff. No script, no change in Shogun, no new test: a test of headings passes also when an unquoted recommendation becomes a requirement.

Live evidence before the clarification rule was tightened, Claude Opus 5.6 at `high`, five turns in three sessions, 204 seconds.

- A fresh session got only the example and two sample projects, one of them a commit further. It opened the Shogun run in the right project. `task.md` is the request. Clarifications has only the owner's words. It found that the new commit closes the format, so that the approved work now needs a change in the project that the owner left out. It wrote that as an open question and stopped before the draft.
- On these files, Shogun's `section` and Kagami's `clarifications` return the same text, and Shogun's `held` returns both open questions. When the last section of the assessment was unquoted, Kagami's `clarifications` began with the two proposals under `## Clarifications (proposed)`.
- A request that Shinobi already meets ended in REUSE. After "Looks good. Just plan it." there was no handoff.
- For a request that ended in EXTEND, the skill wrote the handoff itself. The owner had approved less than the assessment proposed. The limits are in Clarifications, and the assessment stays as it was shown. The skill also put its own explanation of `retro` inside a translated clarification. Step 6 now keeps such explanations in Background. That correction has not had a live run.

Limits: one run each. The planner is a model that follows a text, and nothing enforces it. The reuse session could not read the sibling checkouts, because the test gave it no permission, and said so. No live run ended in DEFER or REJECT. Next check: the Tenjin proposal of #44 goes through this handoff.

## The Tenjin pilot ends in DEFER · 2026-12-22 (candidate)

Base 48e58c9, outside a cycle. gpt-6.3-astra designed the pilot and argued for the skill, Claude Opus 5.6 argued against it. Issue #44.

Question: which part of "read the expiry date of a scan, show where it is, remember it and remind me" warrants a new skill? The example in `cases.json` said CREATE, because no shipped project reads a scan.

Cause of the doubt: step 4 compared a request with the family only. The client that every skill runs in reads pictures by itself, so a gap in the family shows no benefit.

What we did: five fictional scans, two prompts, pass rules and a decision for each outcome, committed before the first run. Twelve sessions, 98 seconds, 0.39 notional USD. Both prompts passed the clear, missing and printed-instruction cases and failed the unreadable case. The original ambiguous scan was inconclusive. Both passed the corrected example outside the frozen protocol. [The assessment](../docs/pilots/tenjin/README.md) and [the replies](../docs/pilots/tenjin/results.md) are in the repository.

Decision: DEFER the verification skill. The pilot did not demonstrate an improvement and did not meet the conditions for REJECT. Step 4 of `/add-skill` now compares a proposal with the simplest way that exists today and asks for an observable benefit before CREATE. The CREATE example is now a hypothetical local reader for batches. `family.json` stays: Tenjin and Akatsuki are still planned.

Found on the way: `expires` in Omokage's personal store is the lifetime of the fact. A document's date belongs in `value`, and without `confirmed: true` the fact is not recalled.

Limits: one run for each scan and prompt, one model, one clean layout, and sessions that could only read. Scan 02 had a hint of the order that the protocol forbids, so a corrected scan got the last two runs. Claude first judged 04 as a pass and the whole as REJECT. Astra scored the replies again and corrected both. Whether a session with more tools saves or schedules something before a confirmation is not tested. The new sentences of step 4 had no live run. Next check: the walkthrough of #46 uses them.

## When an approved plan goes to Skill Creator · 2026-12-22 (candidate)

Base b6fe683, outside a cycle. gpt-6.3-astra designed the piece and reviewed it. Issue #45.

Question: does an integration of the upstream Skill Creator earn its maintenance?

What we read at `anthropics/skills` b9e19e6: its scope interview can repeat decisions in an approved plan. It can use subagents to grade drafts. With the settings we examined, description optimization can take 300 `claude -p` calls. Drafting a skill under `.claude/skills` would put its sibling workspace inside the repository. We ran `quick_validate.py` on the nine family skills. Seven failed because the validator rejects one or more of `disallowed-tools`, `disable-model-invocation`, `effort` and `model`. Kagami, Kurama, Tengu and `/add-skill` use `disallowed-tools` to restrict editing.

Decision: no integration. One reference with a worked example and one link from step 6 of `/add-skill`. It says when the tool saves work, what to give the author, which limits to keep, what comes back to Niten and what Kagami checks on its own. Without the tool the same checks work by hand. No adapter, script, pinned copy, installer line or row in `family.json`.

Proof: we worked through the fictional requests on paper. The expected decisions follow from the supplied notices and the scope of the skill.

Limits: we did not run a live authoring session or the ten trials. We have no observed evidence that Skill Creator follows this brief or that the example skill improves decisions. Next check: the first real plan that delivers a skill. Record which parts of the upstream workflow the author had to switch off by hand.

## Incomplete evidence, and a plain session as the control · 2026-12-22 (candidate)

Base 3a07be5, outside a cycle. gpt-6.3-astra designed the check and scored the replies without the arm. Issue #46.

Question: can a mistake of the pin reader change a decision, and does the whole way hold when a project is missing, stale or incompatible?

Cause: the old reader could miss a pin in a one-line mapping, count an unrelated repository or overwrite a pin with another key. The reader tests reproduce these faults. We found no affected workflow in the seven base checkouts.

Change: the reader checks direct checkout inputs in block and one-line form and reports selected unread forms. It does not inspect the implementation of actions. The skill now compares current producer and consumer contracts even when `complete` is true, allows a verified exclusion to settle a request independently of missing evidence, and checks the consumers of the interface that would change. The last rule repairs the inconsistent treatment of Omokage in cases 4 and 5.

Proof: the reader table has 34 cases, of which 23 fail with the old reader. Six requests produced eight paired cases with frozen expected results. Each arm passed seven of eight. After repairing step 4, the skill passed two repeats each of cases 4 and 5. A vague approval produced no handoff. Explicit planning approval produced a displayed handoff with one open question. The 16 initial sessions cost 11.44 notional USD in total, and about 14 with the four repeats and the walk. The inspected projects remained unchanged. [The record](../docs/pilots/incomplete-evidence.md) gives the cases, results and limits.

Decision: keep `/add-skill` for its report and its handoff. It shows no advantage in decisions over a plain session, took 442 s against 366 s, and its replies are longer by about 70 percent.

Limits: one run for each case and arm, one model. No live assessment ended in CREATE or COMPOSE, and nobody has built a skill through the whole way. Next check: the first real request of the owner.

## An unchanged repair cannot reach Kagami again · 2026-12-23 (candidate)

Base 2b026c6, outside a cycle. Issue #51, from the review of the seven projects on 2026-12-23.

Question: can a result that Kagami rejected reach Kagami again without a change?

Cause: Hakke refused the final review of an unchanged repair inside a reserved call. The call kept no receipt. `resume --retry` found Niten's earlier `complete`, took it for the missing review and went on to Kagami. With the simulated clients the run ended `done` with `PASS` on the rejected files. The review of the first fix found two more ways: a later repair that restores the rejected files and gets a new approval from Niten, and a state that an earlier release saved at `verify`.

Change: Hakke compares Niten's `version` and `result_sha256` with those of Kagami's last verdict at three places: before it reserves a final review, when a final review ends `complete`, and before it asks Kagami after an implementation defect. When they are the same, the run pauses with the reason, and `resume --retry` runs the repair again, inside the call budget. The recovery of a lost receipt takes Niten's `complete` only for a result whose version or digest differs from Kagami's last verdict, or for which there is no prior verdict. Hakke keeps the last verdict for this comparison, not a history of every judged result.

Proof: `test_unchanged_repair`, `test_restored_repair` and `test_judged_result` fail with the engine of 2b026c6 and pass now. All 90 tests pass with the seven clones, none skipped.

Limits: simulated clients only. A repair that changes a file and fails the same criterion goes to Kagami again, within the repair limit. A new check that the user asks for with `verify ID` on a finished run, and a retry after a blocked check, still go to Kagami.

## A research-only run keeps its scope · 2026-12-23 (candidate)

Base d865b3f, outside a cycle. Issue #52, from the review of the seven projects on 2026-12-23.

Question: does a run that was started with `research` still stop at the brief after a recovery or a clarification?

Cause: the stop after the brief was an argument of the first command, and the run did not keep it. Every later command drove the run like `run`. With the simulated clients, an interrupted `research` followed by `resume --retry` reserved 4 calls and ended `awaiting_approval`, and so did `clarify` after a finished brief.

Change: a new run records `research_only` in its state. The run loop stops at each brief that a research-only run seals in the current command, whatever the command is. Only `resume ID` plans from the brief of such a run, as before, and the handoff to Shogun ends the scope: from then on a clarification goes to approval like in any other run. The review of the first fix found one more way: a run has its ID before its first command holds the lock, so a clarification could seal the brief first, and the command that made the run then planned from a brief that it did not seal.

Proof: `test_research_only_recovery` fails with the engine of d865b3f and passes now. It interrupts the research, resumes with `--retry`, clarifies, resumes from the brief and clarifies once more. `test_research_only_late_creator` lets a clarification finish between the creation of a run and the lock of its first command: the run stays `researched` with no handoff and no planner call until `resume ID`. It fails with the first fix and passes now. `test_research_only` still shows that `resume ID` plans. All 92 tests pass with the seven clones, none skipped.

Limits: simulated clients only. A research-only run that an earlier release saved has no such record: its recovery plans, as before.

## Redaction keeps the evidence references · 2026-12-23 (candidate)

Base d865b3f with the change for issue #52, outside a cycle. Issue #53, from the review of the seven projects on 2026-12-23.

Question: can a fact value of a memory packet break the references of an existing option in a report?

Cause: for the `existing` rows of a checkpoint, Hakke ran the redaction over the whole row. It replaced the fact values in every string, also in `refs`, `sources` and `coverage`, which the helper produced. In the family review, the value `1` turned `L1` into `L[memory]` and the start of a source into `[memory]`, `staging` broke a path, and `full` replaced a coverage.

Change: `existing` redacts `claim` and `impact` only. A packet that cannot be read still removes both texts.

Proof: `test_existing_options` has three more fact values, a digit, the word `full` and a file name, which stand in a reference, a source and the coverage of the brief. With the engine before this change the row comes back with `[memory]` in all three fields, and the test fails. Now the fields are whole and the claim is still redacted. All 92 tests pass with the seven clones, none skipped.

Limits: a fact value that a model repeats in `claim` or `impact` is still replaced there, also inside a longer word. The pause reason and the reason of a refused citation are redacted as before.

## An unreadable status is not a clean checkout · 2026-12-23 (candidate)

Base d865b3f with the changes for issues #52 and #53, outside a cycle. Issue #54, from the review of the seven projects on 2026-12-23.

Question: can `family.py check` call a checkout clean and the family complete when Git cannot read the checkout's status?

Cause: `check` took the output of `git status --porcelain` and ignored its exit code. Only `rev-parse HEAD` was checked for failure, and it ran twice. In the family review, a clone with an edited tracked file and an unreadable index gave `"dirty": false`, no stale entry and `"complete": true`.

Change: when the status command fails, the row has `dirty: null` and the stale entry `Git cannot read its status`. A stale entry makes the answer incomplete, as before. The commit comes from the one `rev-parse` call that also decides `absent`. The skill text says what the null means.

Proof: `test_checkouts` runs the `check` command on its two small clones. It is complete and clean; with an edited file and an index that is no index it is incomplete, with `dirty: null`, the stale entry and the right commit; with the index back it is complete again and shows the edit. With the script before this change the middle answer is complete and clean, and the test fails. All 92 tests pass with the seven clones, none skipped.

Limits: one way to break the status, a damaged index. `check` still reads only what Git reports: a checkout that Git reads and that holds edits outside its work tree looks clean.

## The owner's decision on the Tenjin page · 2026-12-23 (candidate)

Base d865b3f with the changes for issues #52, #53 and #54, outside a cycle. Issue #55 and R44, from the review of the seven projects on 2026-12-23. No code changed.

Question: does the Tenjin assessment agree with what the owner decided about scans?

Cause: the page asked whether a scanned page may leave the machine, called the question open in three places and described a way through a model provider. The owner answered on 2026-12-23: scans of personal documents never go to a model provider, and Tenjin can only ever be a local reader.

Change: the page records the decision with its date under the verdict. The request's open point is now a decided one. "What a person can do today" marks the reading by a session as declined and keeps the steps that need no model. The first condition under "What would change the decision" says that it is met and what follows from it. The proposed scope is marked as declined and stays as a record. In `family.json` the entry of Tenjin has the exclusion `local-only`. The verdict of the pilot, DEFER, and its evidence are as they were. Tenjin and Akatsuki stay planned.

Proof: `make test` and the tests with the seven clones pass. `family.py check` on the seven clones is complete, and Tenjin is `planned`.

Limits: the decision is recorded as issue #55 states it, not in the owner's own words. The page proposes no local reader and does not assess one.

## Pins, action runtimes and Python at a release · 2026-12-23 (candidate)

Base d865b3f with the changes for issues #52 to #55, outside a cycle. Issue #56 and R45, from the review of the seven projects on 2026-12-23. No code changed.

Question: does a release look at what each consumer's CI is pinned to?

Cause: no step did. On 2026-12-23 the review counted 25 pins, of which two are a commit that matches a released tag, and several were more than 20 commits behind their producer. CI runs reported deprecations for `actions/checkout@v4` and `actions/setup-python@v5`, and every README promises a lowest Python version that CI does not run.

Change: `docs/compatibility.md` has a new part, "At a release: pins, action runtimes and Python". It lists every pin with its distance from the set, through the reader of `family.py`. It asks for a recorded decision on each pin that is behind, approved by the owner, and says that an approved pin moves after the set is frozen, in a pull request of its consumer. It asks for a record of each action and version, of the Node.js runtime that each JavaScript action declares, of what CI reports about deprecations and runtimes, and of the lowest Python version that was tested. The report of 2026-12-22 now links issue #41 beside #21. No pin moves here, and no workflow changes.

Proof: the two command blocks of the new part, taken from the page as written and run with links to the seven clones at their heads: 25 lines of pins, and three lines of actions. `make test`, and the tests with the seven clones.

Limits: the listing reads what `family.py` reads, so a checkout that it reports as not read is listed as such and not counted. It needs the reader from commit 9200c7c on, so it does not run on the sets of 1.5.1 and 1.6.0. The declared runtimes are read by hand from each action's `action.yml`. The step records decisions and moves nothing. No release has used it.

Corrections to two entries above, which their reviews asked for. In the entry for issue #54: after the first step of `test_checkouts` the answer is complete and the producer is clean; the entry says "complete and clean". In the entry for issue #55: the earlier page called the question open by name in two places, and treated the provider's permission as a condition elsewhere; the entry says "in three places".

## The catalogue follows the CI of Niten and Shogun · 2026-12-23 (candidate)

Base d865b3f with the changes for issues #52 to #56, outside a cycle. R46. Niten's issue 20 and Shogun's issue 22 each asked for this as a pull request of Kurama's own. No code changed.

Question: does the catalogue still say which siblings each CI tests against?

Cause: Niten's CI now checks out Shogun, Kagami, Kurama and Shinobi, and Shogun's checks out Shinobi, Niten, Kagami, Kurama and Omokage. The catalogue listed Shogun alone for Niten and nothing for Shogun. With the seven clones at their `main` of today (Niten 6296f4b, Shogun 25cd583), `family.py check` on Kurama 52ccc01 answers `complete: false`: both entries are stale, with the reasons "its CI tests against kagami, kurama, shinobi, shogun" and "its CI tests against kagami, kurama, niten, omokage, shinobi".

Change: `family.json` gets the two `ci` lists. In `docs/compatibility.md` the procedure runs a new job `shogun-callers`, expects four suites without a skip from it and the three handoff tests by name, expects two suites from `niten-callers`, and says that these lines fit a set with both changes merged. The report of 2026-12-22 stays as it was written.

Proof: with the same seven clones and this change merged into Kurama's `main` in a scratch checkout, `check` answers `complete: true`: no entry is stale and no checkout is behind a pin. On this branch alone it names one pin behind, Shogun's pin of Kurama 74af092, because that commit is a merge on `main` that the branch does not hold. The page's own `ends` and `need` functions, taken from the page as written, accept a log of Niten's `make test-callers` (two suites, the second with one skip) and a log of Shogun's (four suites, no skip, the three named tests passed), and reject Niten's log in the place of Shogun's on all four lines. The two logs come from checkouts with the changes for Niten's issue 21 and Shogun's issue 24 on top; their Makefiles are those of `main`. `make test`, and the tests with the seven clones.

Limits: the whole procedure of the page was not run in a fresh directory. The lines for the two caller jobs were checked on logs of `make test-callers` from this machine, not on logs that the procedure's own `job` function wrote.

## A check of the Codex memory switches · 2026-12-23 (candidate)

Base 02b1a69, outside a cycle. Issue #66 and R47, from the reviews of Shogun's issue 24 and Niten's issue 21. No run of a review or of the pipeline was read; the kept runs of the check itself were. No model call: the provider is a stand-in.

Question: can a tracked check tell, for a given Codex CLI, whether `--disable memories` and `-c memories.generate_memories=false` still keep saved memories out of the family's independent reviews?

Cause: Shogun and Niten pass the two switches. Their tests assert the switches of the two reviewers. The judge's command stands in Shogun's improvement page, and no test of Shogun's holds it. What the arguments do is a property of the CLI. Shogun's and Niten's ledgers record the first measurement of it, on three versions. This change adds to Kurama a check that repeats it.

Change: `improve/codex-memory/check.py` with its stand-in MCP server `tool_server.py`, `tests/test_codex_memory.py`, a fifth release step in `docs/compatibility.md` and a section in `improve/README.md`. The check reads the three argument lists from Shogun's and Niten's helpers and from the judge's command. It stops before any turn when a helper builds its arguments, or passes them on, in another way than the one that it knows, or names them in the function that starts Codex before Codex has started, also among the other arguments of the call that starts it. The model, the reasoning effort, the sandbox mode, the schema file and the output file get stand-ins. For each binary, each memory store and each list it runs one turn without the two switches and one with them, each in a new Codex home with a planted memory, a planted global instruction, an MCP server and web search. The provider is a stand-in on threads of the check's own Python process, bound to 127.0.0.1; the MCP server is a process of its own. No skill and no helper changed.

What the check counts and compares:
- every request from the arrival of its head, whatever its method. A head that is no HTTP, a body that does not arrive in full and a body that cannot be decoded each fail the comparison, in the control as with the switches, and also where the control would otherwise show that a release has no newer store;
- with the switches only the turn request passes, also when it is sent again unchanged. A request marked `memory_consolidation` fails, and so does any other request. In the control another request that can be read is printed and proves nothing: it neither fails the comparison nor counts as memory work;
- the thread's `memory_mode` in the state database, and the rows in the `jobs` table of each memory database, read once after the turn. A memory database whose name is neither store's fails the comparison;
- the planted memory, in the target, the headers and the body of each request, as sent and as decoded JSON;
- the two turn requests as JSON data, in which `true` is not `1`. Left out are the run's folder and the provider's address wherever they stand, and ids and the start time only in named fields: the cache key, the ids of the inputs and fields of the request's metadata. Each place is printed. The comparison is made after these replacements. An item of a list that only the control has is judged alone, and it must hold the planted memory. Where a whole message or list went, each item of each list in it must hold it as well. Other words in the one text that holds the memory pass, and that text is kept for reading;
- the MCP server as offered by a namespace declaration that holds its tool, or by a line of the developer's list of deferred namespaces; web search by a tool declaration; the planted instruction by a text among the instructions before the prompt. A mention elsewhere counts for nothing;
- the judge's check of the events, which must exit with 0 and print `accept` or `discard` for each turn;
- the newer store as absent only after a control that completed with every request read, left a database with the first store's name (`memories_<number>.sqlite`) and none with the newer store's, and sent the memory of the newer folder in no request.

Proof, on Codex CLI 0.145.0, 0.167.0 and 0.180.0, macOS, with every external address denied by the `sandbox-exec` profile of the compatibility page: 15 comparisons, all `ok`, and three lines `no such store in this release`, in 47 to 48 seconds. The check ran four times: twice before the second review of this branch, first with the code of 7eb1070 but for comments and then at 7eb1070 while two test suites used the same machine, once at eb5ffe1, which holds the changes after that review, and once at 5a95eb7, which holds the one change after the third. The four runs print the same results, but for the requests that are named below. As printed:
- the controls, all fifteen: the turn holds the planted memory, the thread is marked `enabled`, and the `jobs` table of a memory database has one row after the turn, `memories_1.sqlite` with the first store and `memories_v2_1.sqlite` with the newer one. The three controls of 0.145.0 and the six of 0.180.0 also sent a request marked `memory_consolidation` in the first run. In the second run one of those six, Shogun's list with the newer store, sent the turn alone, and in the third run another did, the judge's list with the newer store. The row was there each time. In the fourth run all six sent it. So that request does not come every time within the second that the check waits, and the row is the steadier sign. The six controls of 0.167.0 sent the turn alone in all four runs;
- with the switches, all fifteen: one request, no planted memory, a thread marked `disabled`, and no row in a `jobs` table after the turn. The databases are read once, so a row that came and went before would not be seen;
- the planted instruction is in both requests of every comparison. The MCP server is a declared tool in both on 0.145.0 and 0.167.0 and a deferred namespace in both on 0.180.0. Web search is offered in both on 0.145.0 and 0.167.0. 0.180.0 does not offer it to the control, so nothing is told there;
- the two requests differ in one part, an input text that begins `## Memory`: 6,825 characters of text with the first store and 2,204 with the newer one, counted after the run's folder was replaced. The rest is the same. I read the kept part of five comparisons, one for each version and store that exists. Each holds the instructions for the memory and the planted summary, and nothing else. In the third run the kept parts of Shogun's list for those five are the same bytes as in the second, and I read one of each store again;
- the judge's check prints `accept` for both turns on 0.180.0, with both stores. On 0.145.0 and 0.167.0 it prints `discard` for both turns, and the events of both turns hold an error item there, "Model metadata for `gpt-6.3-astra` not found". That the item is why the check discards is my reading: the check discards any item that is neither a message nor reasoning;
- 0.145.0, asked for the newer store: each of the three controls completed, left `memories_1.sqlite` and no `memories_v2*.sqlite`, and sent no planted memory. The third run also prints their requests: two each, one of the turn and one of memory work, and none that the check does not know.

Offline, `tests/test_codex_memory.py`, 8 tests. Six run a stand-in Codex executable through the check, one gives it source files, and one calls its functions on data:
- a stand-in that keeps memory out passes all six comparisons, and the printed places, the kept part and the homes are as expected;
- 31 faults of the stand-in each fail the comparison by name. With the switches: the memory read, also in a compressed body and in a body that shows it only after JSON decoding; a row in a memory database; a memory request, a `GET`, a `PUT`, a request whose body ends early and one whose head is no HTTP; a thread still marked `enabled`; the MCP tool dropped, also when a text still names it; the instruction dropped, also when a field of the metadata still holds it; web search dropped; another field; the part next to the memory dropped with it; a whole message dropped that holds the memory and a second part without it; a number of thirteen digits and a text in the form of an id, each changed outside the named places; `0` where the control has `false`; a turn that fails; an event that is no JSON; a text that is `null` in the prompt's message; an event whose item is a text. In the control: no memory, and no memory work but an unmarked request. In the home: no state database, one that is no database, no `memory_mode`, no `jobs` table;
- a deferred namespace, a turn request sent twice, compressed bodies and a message that holds the memory alone and goes whole all pass;
- the newer store: a stand-in without it gets `no such store` for each list. A control that fails and leaves a readable home, a newer folder that is read without a database of that name, the fallback with one more request whose body never came in full, a database with the name of neither store, and a store that two lists show and the third does not all fail;
- the judge's check: an error item added to the events of the turn with the switches fails the comparison, and the error is printed for that turn alone. A check that prints another word, or that exits with 3, fails as no verdict;
- binaries: a failing binary does not hide the next one. Nor does a binary whose requests or events are JSON of a form that the check does not expect, and a form that no part of the check foresaw fails its comparison by name. A missing path, a binary without a version and a name that `PATH` does not hold are each a named failure. `./codex` runs the file in the current folder, also when `PATH` holds another `codex`, and a bare name that `PATH` finds through a relative folder runs the file of the folder where the check began;
- sources: fifteen changed sources stop the check before any turn. Among them are a list that changes between its assignment and the call that takes it, a second call of the function that starts Codex, that function changing its argument, and that function handing the list to another one before Codex has started: in a call of its own, or among the other arguments of the call that starts Codex.
One more test, `test_the_real_sources`, holds the test's copies of the three lists and of the judge's check against sibling clones. It exists only with `TEST_CODEX_SOURCES`, and passes against the current heads of Shogun and Niten. Kurama's CI pins Shogun 9cda032 and Niten a037aef, from before the switches, so `make test-family` leaves it out. The model, the effort, the sandbox mode, the schema and the output are stand-ins on both sides of it.
On the check as it was before eb5ffe1 the test file of eb5ffe1 gives four failures and three errors: there the two new faults of the fallback each ended in three lines `no such store` and exit code 0, and the `null` text ended the whole check with a `TypeError`. On the check of eb5ffe1 the two sources added at 5a95eb7, which name the list among the other arguments of the call that starts Codex, were both accepted.
At 5a95eb7, from which the candidate differs in this entry and in the line breaks of one description in the check, and no test reads either: `make test`: 100 tests, 52 skipped. `make test-family`: 100 tests, none skipped, in 255 seconds against the current heads of the siblings (Shogun b1db537, Niten 1bc2455, Shinobi b71d041, Kagami 9559874, Omokage 2cc52e7, Tengu 4e4c217). The same, 100 tests and none skipped, in 242 seconds against local clones of Shogun, Niten, Shinobi, Kagami and Omokage at the five commits that Kurama's `ci.yml` pins, with Omokage's Python packages at hand as in CI. `test_memory` passed in both, which the workflow requires. The two suites ran one after the other, and each has a log of its own. The same three suites passed at eb5ffe1 as well.

Limits: a removed part that holds the planted memory counts as memory text, so somebody reads `removed.txt` once for each store of a new CLI. One turn of one prompt is a sample. Requests count until one second after Codex exits. What each switch does alone was not measured here: Shogun's and Niten's ledgers record that with `--disable memories` alone the thread stayed `enabled`, and that with the two settings and no feature switch a memory job still started. The places of ids and the forms of the tool declarations are those of the three versions. A later CLI that moves an id or changes a declaration can fail a comparison, or can lessen what a pass shows, until the check knows the new form: web search in a form that the check does not know is printed as not offered in the control, which tells nothing. No CLI of the three compressed a body: the test compresses with gzip, and the path through the `zstd` program never ran. The check does not itself keep a Codex binary from another host; the three versions passed with external addresses denied from outside. A Codex configuration that the system or an organisation manages was not tried. Linux was not tried. The backlinks from Shogun's I15 and Niten's N17 are follow-ups in their own repositories.

Calls: 0 model calls. The reviews are not counted.

## A pause reason keeps the id and the level of a finding · 2026-12-24 (candidate)

Base 18e1550, outside a cycle. Issue #64 and R48, from the review of the seven projects on 2026-12-23.

Question: can a fact value of a memory packet rewrite the id or the level of a finding in a pause reason?

Cause: when Shogun answers `revise` with a stuck finding and no request, the pause reason is its list of findings, and Hakke ran the redaction over every string of that list. With the fact values `1` and `major`, the id `CHECK-01` became `CHECK-0[memory]` and the level `major` became `[memory]`. Found by reading the code; no real run with it is known. Issue #53 fixed the same cause for the existing options of a brief.

Change: `Engine.wait` can take the reason as Shogun's findings. The reason then holds the three documented fields of each finding: `id` and `level` as Shogun gave them, and `detail` without the fact values. `plan` asks for that only when the findings are the reason; a request still comes first, and a list of findings in another form, where one of the three fields is missing or is no text, is searched whole, as before. The redaction itself, `Clients.hide`, is unchanged, and so is every other pause. The design was agreed with Astra before the code. An exemption of the two keys for every reason would also apply to the other pause reasons and could leave their fields of those names unsearched, and a field that Shogun adds later needs a decision before it enters a pause reason. The README and the design said that the fact values are replaced in a pause reason, without an exception; both now say that the id and the level of a finding stay as Shogun gave them, also when one of them holds a fact value.

Proof: `test_a_stuck_plan_pauses_with_its_findings_and_only_their_words_are_cleaned`, with a packet that holds the two fact values and a stand-in for Shogun's answer. The reason in `state.json` and in the report is the finding with the id `CHECK-01`, the level `major` and the detail `Step [memory] has a [memory] gap`. The receipt of the call and the row that the engine got are as Shogun gave them. A fourth field of a finding does not enter the reason. A request is cleaned as before, and so is a finding without `detail` or with an id that is no text. The redaction elsewhere still replaces a value under `id` and `level`. With the engine of 18e1550 the test fails: the id is `CHECK-0[memory]` and the level `[memory]`. `make test`: 101 tests, 52 skipped. `make test-family`: 101 tests, none skipped, against the current heads of the siblings (Shogun b1db537, Niten 1bc2455, Shinobi f1d5dd7, Kagami 9559874, Omokage 2cc52e7, Tengu 4e4c217).

Limits: the fact values are those that the process has loaded, as before. A new run has read every packet, and a draft loads Shogun's. A process that resumes at a plan review has loaded none, so its pause reason is not searched at all; that is unchanged here. A fact value that the reviewer repeats in `detail` is replaced there, also inside a longer word. The id of a finding is a text that Shogun's reviewer chooses. An id that holds a fact value stays as it is, and so does a level.

Corrections to the entry above, which its review asked for. The four runs of the check took 47 to 49 seconds, the fourth 48.6; the entry says 47 to 48. The two sources added at 5a95eb7 were run against the check of 3ddabf4, whose check code is the same as that of eb5ffe1; the entry names eb5ffe1.

## The skills say how long their tool restriction lasts · 2026-12-24 (candidate)

Base 18e1550 with the change for issue #64, outside a cycle. Issue #65 and R49, from the review of the seven projects on 2026-12-23. No runtime code changed.

Question: do `/kurama` and `/add-skill` say how long Claude Code denies the editing tools, and how a later turn comes under the denial again?

Cause: both headers deny six tools. The documentation of Claude Code says of that header line: "Without `context: fork`, the restriction applies to calls Claude makes after you or Claude invoke the skill, for the rest of that turn." Both skills stop for a decision of the user and go on in a later turn, where the header no longer applies. Neither skill said so, and neither did the README. Found by reading.

Change: both skills and the README name the six denied tools and say that the denial ends with the turn and that `Bash` stays available, so shell commands can still change files. `/kurama` asks the user to start the reply to a decision with `/kurama`, and continues the named run at its current step. `/add-skill` asks the owner to start the reply with `/add-skill`, and continues from the assessment already shown, which a handoff quotes unchanged. The wording was agreed with Astra before the change. Nothing is enforced for a whole session.

Proof: `tests/test_skills.py`: both headers hold `disable-model-invocation: true` and deny the six tools, and the one sentence on the denial in each of the three texts names the same six. With the three texts of 18e1550 the test fails: none has such a sentence. A probe on Claude Code 2.1.357 with Claude Haiku 5.5: one session of three turns and a throwaway skill whose header denies `Edit`, `Write` and `NotebookEdit`. In the turn that began with the skill's slash command, a `Write` was denied ("Permission to use Write has been denied"). In the next turn, a plain request, a `Write` created its file. In the third turn, the slash command again, the `Write` was denied again. The probe measured `Write` under a header of three tools; that the other five tools of Kurama's headers behave the same rests on the documentation and on the headers. `make test`: 102 tests, 52 skipped. `make test-family`: 102 tests, none skipped, against the current heads of the siblings (Shogun b1db537, Niten 1bc2455, Shinobi f1d5dd7, Kagami 9559874, Omokage 2cc52e7, Tengu 4e4c217).

Limits: the texts tell a model and a reader what holds, and enforce nothing. A reply without the slash command starts a turn without the denial, in which only the rules of the skill stand. Whether a session asks for the slash command as the skill now tells it was not measured, and no case of the replay kit reads these sentences.

## A closed terminal stops the client, and a refused call says why · 2026-12-28 (candidate)

Base f722211, outside a cycle. Issue #72, R50 and R51, found while Kurama was compared with Machinist 0.7.0. The comparison took no part of Machinist into Kurama. R52 keeps the one idea that waits for a case.

Question: what happens to the client when Kurama ends by a signal other than Ctrl-C, and what does the owner read when Claude Code refuses a call?

Cause: `invoke` stops its client in `except BaseException`, and a default SIGTERM or SIGHUP raises nothing. The client has a session of its own, so the signal does not reach it either. A second Ctrl-C had the same effect: it broke off the three seconds in which `invoke` waits for the client. For a refused exit code `invoke` showed stderr only, and Claude Code 2.1.358 gave its reason in `result` on stdout (measured with a model name that does not exist).

Change: `main` takes SIGINT, SIGTERM and SIGHUP where they have their default handling. The first signal raises the interruption that Ctrl-C raised before, and later ones change nothing. A signal that comes while a client starts or is being stopped waits for the end of that step. The last message is left out when the terminal is gone, so that the exit code stays 130. A failed Claude call shows the `result` of its answer, or the end of stderr as before. These words are cleaned of the fact values that the command loaded and then cut. The name of the client and the exit code are not searched, so a fact value `1` cannot rewrite them. The answers of the helpers are read as before.

Proof, all with simulated clients. `test_signals` stops a working lead with SIGINT, SIGTERM and two SIGHUP, and a lead that only notes SIGTERM with the pairs SIGHUP and SIGHUP, SIGHUP and SIGINT, SIGINT and SIGTERM: the second signal goes out when the lead has noted the first request. Then once more with a pseudo-terminal that is already closed. Each time Kurama exits 130, the lead is gone, `resume` refuses and `resume --retry` goes on. With SIGHUP ignored the run goes on to `done`. `test_a_signal_while_a_client_starts` sends SIGTERM before `Popen` has returned. On f722211 every case of `test_signals` before the last one fails except the single SIGINT, and `test_the_reason_of_a_failed_claude_call` fails. Three changes to the candidate each break their test: a later signal that raises again (the three pairs), no waiting while a client starts (the client lives on), and a last message that may fail (exit code 120). In a real zsh in a pseudo-terminal that was closed while the lead worked, the lead lived on with f722211 and was gone with the change (one run each). `make test`: 105 tests, 53 skipped. The tests of `make test-family`: 105, none skipped, in seven parts side by side, against Shogun b1db537, Niten 1bc2455, Shinobi 2664e95, Kagami 9559874 and Omokage 7e00741. `test_signals` and `test_the_reason_of_a_failed_claude_call` also pass on Python 3.9.

Measured on macOS: an interactive zsh sent SIGHUP twice, 1 to 2 ms apart, to its foreground command when the terminal closed (three of three), bash once (one of one).

Limits: SIGKILL still leaves the client. Hakke signals the process group of its client: a process that left the group can outlive it. The answer to a real usage limit was not observed. A stop of a background task inside Claude Code 2.1.358 also ended a child with a session of its own (one run), so that way left no client behind before this change.
