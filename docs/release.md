# Kurama 1.7.0 · 2026-12-24

- **Before you upgrade:** this release goes with Niten 1.2.0 and Kagami 1.2.0, and the two change what a Kagami PASS covers. Switch both together, and read [how to upgrade and roll back](upgrade.md) first. Niten's reviewer now has a read-only shell, and Tengu starts only with `/tengu`.
- A result that Kagami rejected no longer reaches Kagami again without a change. When a repair leaves Niten's version and result digest as they were at Kagami's last verdict, the run pauses at `needs_input` with the reason. `resume ID` shows the pause, and `resume ID --retry` runs the repair again, inside the call budget. Before, `resume ID --retry` could take Niten's earlier `complete` for a lost review, and Kagami judged the rejected files a second time.
- A run that was started with `research` stays research-only. It stops at each brief that it seals, also after an interrupted call and after `clarify`. Only `resume ID` plans from its brief, and from then on the run goes on like any other. Before, a recovery or a clarification went on to a plan that nobody asked for. A run that 1.6.0 started is not protected in this way.
- With `--memory`, Kurama no longer rewrites the references in what it reports. In `existing`, only `claim` and `impact` of an option are searched for the fact values of the packets: `refs`, `sources` and `coverage` stay as the helper gave them. In a pause reason that is Shogun's list of findings, only `detail` is searched: `id` and `level` stay as Shogun gave them, also when one of them holds a fact value. Keep reports private, as before.
- `/kurama` denies `Edit`, `Write`, `NotebookEdit`, `Agent`, `WebSearch` and `WebFetch` from its invocation to the end of that turn, as before. The skill and the README now say so, and that `Bash` stays available. To renew the denial on a later turn, start your reply with `/kurama`, your decision and the run ID.
- Runs and approval keys of 1.6.0 work unchanged. A way back to 1.6.0 loses the two new stops and can leave a Kagami PASS that the other version does not confirm: see [the guide](upgrade.md#roll-back).
- Known limit: when 1.7.0 resumes a run that 1.6.0 left with a reserved second Kagami call and no receipt, and recognizes the unchanged rejected result, `retro` counts one more Kagami check without a verdict. The rejected result stays blocked.
- For maintainers: `/add-skill` has a sixth step. After the owner says what to plan, it shows one document that hands the assessment to Shogun. The skill still writes nothing and starts nothing. Its pin reader reads checkout inputs in block and one-line form and names the forms that it cannot read, and a checkout whose `git status` fails is no longer taken for a clean one. New pages: [from an approved plan to a skill](../.claude/skills/add-skill/references/authoring.md), and the pilots [Tenjin](pilots/tenjin/README.md), which stays deferred, and [incomplete evidence](pilots/incomplete-evidence.md). [The compatibility page](compatibility.md#at-a-release-pins-action-runtimes-and-python) has a review of CI pins, action runtimes and Python for each release, and `improve/codex-memory/check.py` asks a Codex CLI whether the two memory switches of the reviewers still work.

# Kurama 1.6.0 · 2026-12-22

- A new run asks for Claude Opus 5.6 at `high` for the researcher, the planner and the Niten lead, instead of Claude Opus 5.5 at `xhigh`. The reviewers stay on Codex Astra 6.3 at `xhigh` and Kagami at `max`. A run that exists keeps its models. No live comparison of the two profiles was made.
- **Before you upgrade:** Kurama now accepts Shinobi only at `high`. A copy of `models.json` that you pass with `--models` and that still says `xhigh` for Shinobi is refused, until you change that row. To stay on Opus 5.5, name it in the copy.
- `retro ID` and `budget ID` name the models that ran in the two Claude calls that Kurama starts itself, the researcher and the Niten lead: `reported_models`, from the client's own reply. It is null for a call whose reply or receipt names none, as in a run of 1.5.1. The requested profile stays under `models` in `retro ID`. See [the fields](integration.md#caller-contract).
- `retro ID` splits the wall time into parts that add up to it: calls, Hakke's own work, the time in which no command ran, grouped by phase, and the time that nobody can tell. For this Hakke logs in the run folder when a command that takes the lock starts and when it ends. A run of 1.5.1 has no log, so everything outside its calls is `unattributed`. The `seconds` of a review that `resume --retry` recovers no longer include the stop, and are null when the log does not show where the lost command ended. A review that 1.5.1 recovered has no log and still includes it. See [the parts](integration.md#caller-contract).
- Runs and approval keys of 1.5.1 work unchanged. Fields are only added. See [how to upgrade and roll back](https://github.com/killabayte/kurama/blob/v1.6.0/docs/upgrade.md).
- For maintainers: `improve/replay.py run --models FILE` runs the cases with another profile, and `compare --vary LEAF` accepts two results as a pair only when they differ in that one setting. `run --trials N` repeats every job, and `compare` ends with a decision that can refute a switch and never proves one. `compare --summary` prints a table that can be published. The report also shows what each verified solve cost, with the failed trials in the sum and the unknown parts named, and in which stage two arms first differ: the brief, the plan, the final tree or the verdict.

# Kurama 1.5.1 · 2026-12-21

- When Shinobi refuses a cited file because it holds a possible credential or has a private name, Kurama researches once more by itself and gives the researcher the reason. Before, the run paused at `needs_input` with a reason that only `resume ID --retry` could act on. The standalone Shinobi skill corrects such a citation in its own session. The automatic call happens once until a brief is ready. It costs one call unit and one of the `--max-repairs`, and `--max-repairs 0` switches it off. A second refusal and every other rejection pause as before.
- `retro` counts automatic correction decisions as `corrections`, separately from the operator's `retries`. The call itself counts when Hakke reserves it.
- Runs and approval keys of 1.4.0 and 1.5.0 work unchanged. See [how to upgrade and roll back](https://github.com/killabayte/kurama/blob/v1.5.1/docs/upgrade.md).
- Codex 0.145 or later is needed: the current Shogun, Niten, Kagami and Tengu start their reviewers with a setting that older versions do not have.
- Known limit: nothing tells the Niten lead to repeat a browser check after a later edit or to name the version it saw. When a criterion needs a browser, read `checks_and_observations` in `niten/*/reviews/final-*/request.json` under the run's `plan` folder. Repeat the check if the notes do not show that it saw the final files.
- This release includes 1.5.0, which has no tag of its own.

# Kurama 1.5.0 · 2026-12-21

- Every reply of a run command has `existing`: the existing options that the brief found, each with how far it meets the request, its limits, its check and whether its sources are unchanged since the brief. See [the fields](integration.md#caller-contract).
- When a new brief says that an existing command or setting already meets the whole request with no change, `run` and `plan` stop once at `researched`, before the plan calls. `stop ID` ends such a run, or any run at its brief or its plan that has had no implementation: phase `stopped`, no changed file, never acceptance. `can_stop` in a reply says whether it applies. `resume ID` plans a change anyway. A request that needs new work goes to approval as before.
- The researcher can ask Shinobi's dependency graph through one tool and still has no shell. The answers are leads: the brief cites only pinned lines. `SHINOBI_GRAPH=off` leaves the tool out, also for the next call of a run that started with it. A tool that fails says so and research goes on. This needs Shinobi 1b1bc96 or later. An earlier Shinobi works as before, without the tool.
- The Niten lead follows the plan's decisions, uses what the project already has where the plan leaves a choice, and reports `blocked` when a decision proves unworkable. This is what Niten's own skill says since a037aef.
- `retro` has the outcome `stopped`, `reuse_offered`, a `stops` count and the graph questions of each research call. `doctor` reports `graph`.
- Runs and approval keys of 1.4.0 work unchanged. A brief without `coverage` shows an empty `existing`. CI pins Shogun 9cda032, Niten a037aef, Shinobi 1b1bc96 and Kagami 7562bdb.

# Kurama 1.4.0 · 2026-12-19

- `retro ID` prints the retrospective of a run as JSON, and `retro ID --text` as plain lines: each visit to a skill in order, wall time, time in calls, the tokens and the cost that a client reported, repairs and the Kagami checks. It reads the saved steps, the calls, their receipts and the `stats` of Shogun and Niten. It starts no model and leaves the run as it is. An unknown number is null in JSON and `?` in text, never zero. Only `accepted` means acceptance. See [the fields](integration.md#caller-contract).
- Shinobi's run record now holds the effort of Kurama's researcher. Kurama sets `CLAUDE_EFFORT` for Shinobi's `init`, which runs outside the researcher's session.
- For maintainers: `/add-skill REQUEST` in the Kurama checkout assesses where a proposed capability belongs before anyone builds it. [family.json](../family.json) is the index of the seven projects and of two planned ones. The skill reads only and returns one of `REUSE`, `EXTEND`, `COMPOSE`, `CREATE`, `REJECT` or `DEFER`. The installer does not link it, and no run uses it.
- Runs and approval keys of 1.3.0 work unchanged. The JSON responses of the existing run commands do not change.

# Kurama 1.3.0 · 2026-12-19

- `rate ID` records one rating of the whole run. Send `{"rating": N, "change": "..."}`, with N from 1 to 5, on stdin. Kurama screens the text as a user message and writes the rating where the improvement cycles of the skills read ratings: with Shinobi’s `feedback`, in `feedback.md` of the current Shogun run if the run has a plan, and with Kagami’s `feedback` for the newest plan of the run that Kagami checked. The skill asks for the rating after `done` and when you give up a run that has a report.
- `rate` starts no model and leaves the run state as it is. Runs and approval keys of 1.2.0 work unchanged.

# Kurama 1.2.0 · 2026-12-19

- Optional project memory from [Omokage](https://github.com/killabayte/omokage) 1.0.0. `run`, `plan` and `research` take `--memory FILE` once per reader. Kurama checks each packet’s fields and digest without the key and rejects the run on a bad or expired packet. Use packets from one Omokage scope. Keep the files outside the target repositories.
- Each packet goes only to the Shinobi researcher, the Shogun planner or the Niten lead. Reviewers and Kagami get none. The approval key covers every packet. This needs a Shogun with `draft --memory`.
- The run keeps pins and file paths, not the packets. Kurama reads a file again before each delivery. Leave the files in place until the run ends. The private run files keep what the models wrote. In a pause reason Kurama replaces the exact fact values that the same command read with `[memory]`.
- `implement`, `resume` and an unfinished `verify` stop before approved work until you run the Omokage check lines that Kurama prints after approval. Each saves a receipt that Kurama accepts once, for this run step and for 15 minutes. Kurama never runs Omokage and never sees the passphrase. See [design](design.md#memory).
- `doctor` reports whether an Omokage clone is present. It stays optional. Runs without `--memory` behave as in 1.1.0, and their approval keys do not change.
- Kurama needs a Niten whose `status` reports `version` and `result_sha256` (e393414 or later). The path for an older Niten is gone.

# Kurama 1.1.0 · 2026-12-18

- Kurama no longer accepts the Murakumo names: `murakumo.py`, `/murakumo`, `install.py --legacy`, `MURAKUMO_HOME`, `MURAKUMO_FAMILY` and the `murakumo` state folder. Finish Murakumo runs with Kurama 1.0.0, or set `KURAMA_HOME` to the old state folder.
- `kurama optimize` is gone. Start `/tengu` yourself in the family folder.
- Shogun and Niten now default to Claude Opus 5.5 at `xhigh`, with Codex Astra 6.3 at `xhigh` as the reviewer. `models.json` asks for the same profile.
- Kurama needs Shinobi’s `research-policy.md` (4145a02 or later). `doctor` reports it if it is missing.
- A research retry sends the last rejection to Shinobi. Quick start tells you to allow the plan's checks before implementation.
- Delete an old `/murakumo` link or an old `~/.local/bin/kurama` wrapper yourself. The installer leaves files it did not create.

# Kurama 1.0.0 · 2026-12-18

Kurama now checks the researcher's excerpts before sealing and verifies the identity of a recovered acceptance result. Local research works without Exa. The result links to Kagami’s own evidence card.

- Run `kurama --version` to identify this release. The installer only creates links.
- Finish active work before updating. Older research receipts lack excerpts. Older Niten versions need a fresh Kagami check after an interrupted verification.
- Kurama passes the saved Kagami profile through the environment.
- `optimize` now prints instructions for a user-started `/tengu` review. Murakumo aliases remain available for this release.
