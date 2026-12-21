# Hakke · Design and recovery

Hakke advances one foreground run across trusted Git worktrees. The [CLI](integration.md) owns checkpoints. Each sibling decides its part. The user owns permissions, scope and approval. See the [flow](../README.md#how-it-works).

## What carries forward

1. **Research.** Claude returns English renderings, findings and local excerpts. Hakke compares each excerpt with Shinobi’s `read` reply after normalizing whitespace. Shinobi seals the brief and hands it to Shogun only when no blocking gap remains. The brief can name [existing options](#existing-options-and-the-graph).
2. **Planning.** Shogun drafts and reviews the plan. Hakke reads ordered, distinct `## Stage N: title` headings outside fenced examples. A human must approve this version.
3. **Approval.** The key hashes the Shogun review ID and digest, plan path, original turns, targets, stage order, requested model settings and the bytes of the plan, context, task, settings, Shinobi report and evidence. With memory it also hashes each packet’s reader, scope, versions, digest and file path. It checks consistency. It cannot authenticate a person. Shogun must still report `reviewed` at approval and at Niten start.
4. **Implementation.** The lead follows the plan's decisions and uses what the project already has where the plan leaves a choice. When a decision proves unworkable, it builds no other design and reports `blocked`. You decide with `clarify`, and the new plan is reviewed again. Niten records the starting state, reviews each stage and reviews the full change. A cited target may now change. The static handoff stays bound. Hakke stops on changed external sources, reviewer settings or stage order.
5. **Acceptance.** Kagami checks the request blind, then inspects the implementation in the same thread. Kagami owns citation checks and the verdict. Hakke requires Niten completion before and after the check. It links Kagami’s own Markdown report on PASS.

## Routes

| Finding | Next action |
| --- | --- |
| Implementation defect | Keep approval. Repair the final result, repeat final review and check acceptance again. An unchanged result cannot advance. |
| Plan defect | Put escaped observations in Background, then redraft, review and seek fresh approval. |
| Research gap | Research again with the original turns and findings. Review and approve the replacement plan. |
| Blocked | Resolve the cause and retry. |
| Requirement conflict or repair limit | Pause for a user clarification. |

`verify` records the route and stops. `resume` can act on it. Earlier edits remain after replanning. Niten takes a new baseline for a new plan version. Inspect the full worktree before approving the replacement.

## Existing options and the graph

Hakke starts the researcher and the Niten lead with its own instructions, so what Shinobi's and Niten's skills say about existing options has to be said there too. Shogun's planner and the three reviewers run through their own helpers.

1. **What the brief says.** The researcher reads Shinobi's whole policy, which looks for an existing command, setting or helper first. An `alternative` can hold a `coverage`. Full coverage can still need an edit: a setting that exists and must be turned on. So the researcher may also name, in Hakke's own `reuse` field, the one finding whose option meets the whole request with no change to any file. Hakke keeps that number only for a finding that says full coverage. Shinobi never sees the field.
2. **The checkpoint.** Every report lists these alternatives under `existing`, with the claim, the limits and the check that the brief gives, and with `current`, which is about the option's own cited lines. A changed file among them, a changed sealed brief, a brief that Shinobi has retired or replaced and a check that does not answer within a minute all withdraw the recommendation in `next`.
3. **One pause.** When a new brief names an option that needs no change, in a run that has had no implementation call, `run` and `plan` stop at `researched`, before the plan calls. `stop ID` ends the run: phase `stopped`, no changed file, never acceptance. `resume ID` plans a change anyway. One rule decides the pause, the offer in `next`, `can_stop` in the report and what `stop` accepts: the run stands at its brief or its plan and has made no implementation call. After a research gap or a `clarify` that follows implementation, the earlier edits are still in the worktree, so there is no pause and no offer, and `next` says to inspect them. Hakke records that the user stopped and not why.
4. **The graph.** With a Shinobi that has `graph`, without `SHINOBI_GRAPH=off` and outside Claude Code's safe mode, which loads no tool server, the researcher gets one more tool, `graph`, from a small server that Hakke starts for that call ([graph.py](../hakke/graph.py)). The researcher still has no shell. The tool passes a question to `shinobi.py graph` as an argument list, for the repositories of the run only, and returns Shinobi's answer. For that it starts a Shinobi run of its own with `init --offline` and removes it at the end. Shinobi keeps no index: every question reads the tracked files anew. So no index can be stale. An answer can be: a line changes between the answer and the pin. `read` pins the current text. A differing excerpt pauses the run with the reason, and `resume ID --retry` researches again with it.
5. **Leads only.** A row of the graph is no evidence. The brief cites only what `read` pinned. The answers stay in the researcher's session. Hakke writes none of them into the task, the clarifications or any file of the Shogun run, so Kagami's blind turn cannot see one. `RUN_DIR/graph.jsonl` holds one line per question with the call, the kind of question, the status and the seconds, and no name.
6. **Fallback.** Any failure of the tool is an answer with `status: unavailable` that says to search as usual. `SHINOBI_GRAPH=off` leaves the tool out of the next research call, also for a run that started with it. Without the tool the call is the same as before.

## Memory

Memory is off unless a run starts with `--memory FILE`. Each file is an [Omokage](https://github.com/killabayte/omokage/blob/main/docs/integration.md) context packet that the operator exported for one reader.

1. **Validation.** Hakke enforces Omokage’s packet contract: the exact fields and their types, the schema `omokage.context.v1`, a reader of `shinobi`, `shogun` or `niten`, one to five facts sorted by key, positive integer versions, at most 4,096 canonical bytes and a SHA-256 that equals the digest of the canonical payload. It rejects a fact past its expiry date. The date is local and includes the last day. It accepts one packet per reader and one scope per run. It rejects a packet file inside a target repository, because Niten snapshots untracked files there. Shinobi’s credential preflight screens each fact value and source like a user message. Any failure rejects the run. Hakke never drops a fact.
2. **Storage.** The run state holds the reader, scope, version map, digest and file path of each packet, not the packet. Before each delivery Hakke reads the file again and stops if its digest differs. Call receipts and the other run files under `KURAMA_HOME` are private local records of what the models wrote. The state file is one of them. It holds the lead’s evidence. Hakke keeps them verbatim, as Shogun keeps its own run files, and the next step reads them unchanged. A model can repeat a fact there. Hakke cleans one thing, the pause reason. Before it writes a reason into the state, it replaces each exact fact value of the packets that the same command loaded with `[memory]`. It reads no file for that. A command that starts a run loads every packet. A later command loads the packets it delivers. Status shows the pins and this reason. A command that loaded no packet leaves the reason as the model wrote it. Examples are `verify` and a command that continues from the receipt of an interrupted call. The list of existing options is cleaned in the same way, and for it every report reads all packets of the run again. If one cannot be read, the report leaves the text of the options out.
3. **Routing.** Shinobi and the Niten lead get their own packet in the request, with a note that it is untrusted evidence. The Shogun planner gets its packet through `draft --memory FILE` on every draft. A review loads no packet. Shogun adds the file to that planner request only. It is no run file and no reviewed input, so Shogun’s reviewer, Niten and Kagami cannot read it. That planner call saves no Claude session. A model can still repeat a fact in the brief, the plan or its evidence, and later steps read those. Shogun gives the planner’s message to its reviewer, so that message can repeat a fact too. The planner is told to cite the original source.
4. **Freshness.** After approval and until the run is done, every report comes with one check line per packet on standard error. The lines are plain text, not JSON, so a copy from the terminal runs as shown. A line sends the pins and a nonce to Omokage in the operator’s terminal and saves the answer as a receipt in the run folder. It keeps Omokage’s exit status. The nonce is a digest of the run ID, the approval and the number of saved steps. `implement`, `resume` and an unfinished `verify` first require a receipt for every packet with `current`, the pinned digest, the current nonce and a check time from 0 to 900 seconds ago. The gate covers every approved, unfinished run, with or without `--retry` or `--extend`, and runs before they change anything. A recorded result needs no check and no packet file. A passed gate saves a step, so its receipts cannot serve another command. Approval moves the nonce too. The gate runs once per command, not again during a long implementation. After a failed check the operator reviews the facts and starts a new run with new packets.

Hakke never runs Omokage. Omokage reads its passphrase once per command, from a private terminal or a one-shot descriptor, and needs its own Python package. A run started from Claude Code has no private terminal, and a descriptor opened there would be within reach of a model client. So one path serves the terminal and the skill, and the key never comes near Hakke. A receipt shows that Omokage answered for this packet and this run step. It guards against a forgotten or misplaced check. It cannot authenticate a person, just as the approval key cannot.

Hakke never writes to the store.

## Records and recovery

The primary worktree’s absolute path selects a project under the [state root](../README.md#settings). A run holds `state.json`, `task.md`, research and `call-N.json` receipts. The Shogun plan, Niten snapshots and Kagami checks stay under the primary worktree’s `.shogun/plans/`. Keep both sets of records.

Hakke locks targets in sorted order and saves a reservation before dispatch. One clean stage costs three units through planning, two for implementation and review, one for final review and two for Kagami. Failed attempts stay charged. The shared repair limit covers revisions and upstream returns. Clarification resets repairs and retains spending.

1. Read `status ID`. A checkpoint records the last event. Use `verify ID` for fresh acceptance before committing.
2. With a saved receipt, use `resume ID`. A recovered Kagami verdict must match Niten’s live plan version and final snapshot digest. If either is missing or different, Hakke pauses. Inspect the result before requesting a fresh check with `resume ID --retry`.
3. With no receipt, check for a running client and partial edits. Only then acknowledge possible repetition with `resume ID --retry`. If Niten already recorded a successful review, Hakke can adopt it. An interruption between an edit and a receipt can still repeat work.
4. At a budget stop, inspect `budget ID` before `resume ID --extend N`. For changed requirements, send new user text to `clarify ID`.

Use one state root per set of targets. Avoid concurrent editors and external reviews. Prompts cannot enforce permissions. Keep credentials and deployment access out of the worktree and clients. Review retained sessions and local records before sharing anything.

[CI](../.github/workflows/ci.yml) records the exact sibling pins. All automated checks use simulated providers.
