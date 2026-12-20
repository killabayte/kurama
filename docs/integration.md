# Integration

Run `python3 kurama.py [--family DIR] [--models FILE] COMMAND` from the primary Git worktree. The optional CLI link and the Claude Code skill use the same engine. Keep one state root, worktree path and set of trusted clones throughout a run.

## Caller contract

| Command | Input and effect |
| --- | --- |
| `--version` / `doctor [--local]` | Version text or a JSON dependency check. No model turn. `omokage` reports whether the optional clone is present. |
| `research` / `run` / `plan` | Read stdin. With `--turns`, send a JSON array of user strings. Research stops after sealing. Run and plan go to approval. Repeatable `--memory FILE` adds one Omokage context packet per reader. |
| `list` / `status ID` / `budget ID` | Run IDs and phases, a saved checkpoint or reservations with partial usage. |
| `approve ID KEY` | Record a fresh human decision. Stop at `ready`. |
| `implement ID` | Start or continue approved work through acceptance. A run with memory first needs a fresh Omokage check receipt for every packet. |
| `clarify ID` | Append one user message from stdin, retire approval and restart research. |
| `resume ID [--retry] [--extend N]` | Continue through the next gate. Retry acknowledges partial effects. Extend adds call units. Approved work with memory needs the same receipts as `implement`. Without them, retry and extend change nothing. |
| `verify ID` | Check a completed Niten result. Save the route without performing a repair. An unfinished verification of a run with memory needs the receipts too. |
| `rate ID` | Read `{"rating": 1-5, "change": "..."}` on stdin for a run that has a `report`. Screen the text as a user message. Record this one rating of the whole run where the improvement cycles of the skills read ratings: in Shinobi, in the current Shogun run if the run has a plan, and in Kagami for the newest plan of the run that Kagami checked. No model turn. The run state stays as it is. |
| `retro ID [--text]` | Print the retrospective of a run: JSON with `schema: kurama.retro.v1`, or plain lines with a timeline and a table. Read the saved steps, the calls, their receipts and the `stats` of Shogun and Niten. No model turn, no lock, no change of the run. |

Creation flags are `--local`, repeatable `--repo PATH`, `--max-calls N` and `--max-repairs N`. [Defaults](../README.md#settings) apply to new runs. Runs retain the family path and requested profiles.

Read JSON on stdout. Progress and errors go to stderr. A run response includes `id`, `phase`, `next`, `run_dir`, `report` (research), `plan` (directory), `approval_key` at approval, `verdict`, `result`, `reason`, `pending` and limits. Paths can be null. A run with memory adds `memory`: one row per packet with `reader`, `scope`, `versions` and `sha256`, without fact values. After approval and until the run is done, stderr ends with one plain check line per packet. Treat only `phase=done` and `verdict=PASS` as recorded acceptance. Never infer current delivery from a saved status.

A retrospective has `outcome` (`accepted`, `awaiting_approval`, `needs_input`, `unfinished_call` or `incomplete`), `last_phase`, `verdict`, `accepted`, `first_pass`, `acceptance`, `time`, `visits`, `hops`, `units`, `counts`, `skills`, `attempts` and `models`. Only `accepted` means recorded acceptance: `done` with `PASS`. `unfinished_call` means that a call has no saved step: it still runs, or it stopped.

An attempt is one reserved call, and its index is stable. A visit is one or more attempts in sequence for one skill, and a hop is a change of skill. For a Kagami attempt, `verdict` is Kagami's reply and `accepted` says whether Hakke recorded acceptance from it. `acceptance` and `first_pass` use only the checks that a saved step recorded. `first_pass` says whether Hakke accepted at the first of them. A check that replied `BLOCKED` does not count for it. `first_pass` is null when no check counts, or when the first one has no receipt and no acceptance. In `counts`, `repairs` are the returns to Niten after `IMPLEMENTATION_DEFECT`. `replans`, `research_returns` and `revisions` are the other rounds that use the `--max-repairs` limit. `rechecks` are the `verify` requests for a finished run.

A counter is `{"value": N, "measured": M}`: `value` is null when no call reported it, and `measured` counts the calls that did. Tokens stay apart for Claude and Codex. `unread_plans` counts the plans whose Shogun or Niten `stats` did not answer. `wall_seconds` goes from the first saved step to the last. The `seconds` of an attempt go from its reservation to the file time of its receipt, and `call_seconds` adds them up. They are null for a call that no step has recorded, for a lost receipt and for a file time after the last saved step. When `resume --retry` recovers a Niten review that Hakke lost, the receipt gets the time of the recovery, so the `seconds` of that attempt include the stop. `models` holds the configured models and efforts. The saved steps do not say when a command starts or stops, so the retrospective does not split the rest of the wall time into Hakke's own work and the operator's time. Fields are only added.

Exit 0 includes ordinary stops. Standalone verification exits 1 for a repair route. Exit 2 covers errors, a failed doctor and `needs_input`. An interrupted process can exit 130. Inspect status before retrying.

## Sibling contract

| Owner | Interface Hakke uses |
| --- | --- |
| [Shinobi](https://github.com/killabayte/shinobi/blob/main/docs/integration.md) | Published `clean` and online `require` preflights. Read `research-policy.md` whole. `init --json` with `CLAUDE_EFFORT` set to the researcher's effort, `read` with whitespace normalized for comparison, `seal`, then `handoff --shogun`. `feedback` for a rating. An `alternative` finding may hold `coverage` (`full`, `partial` or `none`): how far an existing option meets the request. Shinobi 9f526f0 or later checks it and shows it in the brief. An earlier one keeps it in `evidence.json` only. |
| [Shogun](https://github.com/killabayte/shogun) | Set planner and reviewer variables at handoff. Call `draft`, `review`, `status`, `stats --json`. Add `--memory FILE` to `draft` for the planner’s Omokage packet. Bind the review ID, digest and [handoff files](design.md). Put verifier observations only in Background. Append a rating to `feedback.md` in the run. |
| [Niten](https://github.com/killabayte/niten) | `NITEN_SHOGUN`, `start` with repositories, stages and reviewer flags, `review --stage` with evidence on stdin, `status`, `stats --json`. Require complete and no changed sources for acceptance. |
| [Kagami](https://github.com/killabayte/kagami/blob/main/docs/integration.md) | `verify.py RUN --niten PATH` with `KAGAMI_MODEL` and `KAGAMI_EFFORT`. Accept exits 0, 1, 2. Route the verdict. The Markdown card sits beside `report.json`. `skills/kagami/scripts/kagami.py feedback RUN` for a rating. The retrospective reads `verdict`, `criteria`, `checks`, `other`, `usage`, `model`, `effort` and `result_sha256` from the saved reply. |
| [Omokage](https://github.com/killabayte/omokage/blob/main/docs/integration.md) | Optional. Read `context` output files. Enforce the packet contract and the digest of the canonical payload. Reject an expired fact and a file inside a target repository. Store the pins and the file path, not the packet. After approval print one plain shell line per packet. It pipes `reader`, `versions`, `sha256` and a `nonce` to `check` and saves stdout as `RUN_DIR/current-READER.json`. The operator runs it. Require `current`, the pinned `sha256`, the current `nonce` and a `checked` time from 0 to 900 seconds ago. Hakke never calls Omokage. |

Never accept or replay a Kagami receipt unless Niten confirms both `version` and `result_sha256`.

[CI](../.github/workflows/ci.yml) is the pin list. Exercise new pins with `make test-family` and rerun affected caller suites before moving them. The doubles test the handoffs. They cannot establish provider access or model quality.
