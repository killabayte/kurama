# Integration

Run `python3 kurama.py [--family DIR] [--models FILE] COMMAND` from the primary Git worktree. The optional CLI link and the Claude Code skill use the same engine. Keep one state root, worktree path and set of trusted clones throughout a run.

## Caller contract

| Command | Input and effect |
| --- | --- |
| `--version` / `doctor [--local]` | Version text or a JSON dependency check. No model turn. |
| `research` / `run` / `plan` | Read stdin. With `--turns`, send a JSON array of user strings. Research stops after sealing. Run and plan go to approval. |
| `list` / `status ID` / `budget ID` | Run IDs and phases, a saved checkpoint or reservations with partial usage. |
| `approve ID KEY` | Record a fresh human decision. Stop at `ready`. |
| `implement ID` | Start or continue approved work through acceptance. |
| `clarify ID` | Append one user message from stdin, retire approval and restart research. |
| `resume ID [--retry] [--extend N]` | Continue through the next gate. Retry acknowledges partial effects. Extend adds call units. |
| `verify ID` | Check a completed Niten result. Save the route without performing a repair. |
| `optimize` | Return `cwd`, `next` and a native `/tengu` prompt. No session starts. |

Creation flags are `--local`, repeatable `--repo PATH`, `--max-calls N` and `--max-repairs N`. [Defaults and migration](../README.md#settings) apply to new runs. Runs retain the family path and requested profiles.

Read JSON on stdout. Progress and errors go to stderr. A run response includes `id`, `phase`, `next`, `run_dir`, `report` (research), `plan` (directory), `approval_key` at approval, `verdict`, `result`, `reason`, `pending` and limits. Paths can be null. Treat only `phase=done` and `verdict=PASS` as recorded acceptance. Never infer current delivery from a saved status.

Exit 0 includes ordinary stops. Standalone verification exits 1 for a repair route. Exit 2 covers errors, a failed doctor and `needs_input`. An interrupted process can exit 130. Inspect status before retrying.

## Sibling contract

| Owner | Interface Hakke uses |
| --- | --- |
| [Shinobi](https://github.com/killabayte/shinobi/blob/main/docs/integration.md) | Published `clean` and online `require` preflights. Read `research-policy.md` whole when available. `init --json`, `read` with whitespace normalized for comparison, `seal`, then `handoff --shogun`. |
| [Shogun](https://github.com/killabayte/shogun) | Set planner and reviewer variables at handoff. Call `draft`, `review`, `status`, `stats --json`. Bind the review ID, digest and [handoff files](design.md). Put verifier observations only in Background. |
| [Niten](https://github.com/killabayte/niten) | `NITEN_SHOGUN`, `start` with repositories, stages and reviewer flags, `review --stage` with evidence on stdin, `status`, `stats --json`. Require complete and no changed sources for acceptance. |
| [Kagami](https://github.com/killabayte/kagami/blob/main/docs/integration.md) | `verify.py RUN --niten PATH` with `KAGAMI_MODEL` and `KAGAMI_EFFORT`. Accept exits 0, 1, 2. Route the verdict. The Markdown card sits beside `report.json`. |
| [Tengu](https://github.com/killabayte/tengu) | Check for the native skill only on `optimize`. The user chooses when to run it. |

Shinobi 355d937 predates the policy file. Hakke supplies brief public-source rules on that revision. Niten b346afa lacks result identifiers. A fresh check uses Kagami’s before and after snapshot checks. Never replay a Kagami receipt unless Niten confirms both `version` and `result_sha256`.

[CI](../.github/workflows/ci.yml) is the pin list. Exercise new pins with `make test-family` and rerun affected caller suites before moving them. The doubles test the handoffs. They cannot establish provider access or model quality.
