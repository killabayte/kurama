# Hakke · Design and recovery

Hakke advances one foreground run across trusted Git worktrees. The [CLI](integration.md) owns checkpoints. Each sibling decides its part. The user owns permissions, scope and approval. See the [flow](../README.md#how-it-works).

## What carries forward

1. **Research.** Claude returns English renderings, findings and local excerpts. Hakke compares each excerpt with Shinobi’s `read` reply after normalizing whitespace. Shinobi seals the brief and hands it to Shogun only when no blocking gap remains.
2. **Planning.** Shogun drafts and reviews the plan. Hakke reads ordered, distinct `## Stage N: title` headings outside fenced examples. A human must approve this version.
3. **Approval.** The key hashes the Shogun review ID and digest, plan path, original turns, targets, stage order, requested model settings and the bytes of the plan, context, task, settings, Shinobi report and evidence. With memory it also hashes every packet. It checks consistency. It cannot authenticate a person. Shogun must still report `reviewed` at approval and at Niten start.
4. **Implementation.** Niten records the starting state, reviews each stage and reviews the full change. A cited target may now change. The static handoff stays bound. Hakke stops on changed external sources, reviewer settings or stage order.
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

## Memory

Memory is off unless a run starts with `--memory FILE`. Each file is an [Omokage](https://github.com/killabayte/omokage/blob/main/docs/integration.md) context packet that the operator exported for one reader.

1. **Validation.** Hakke requires the schema `omokage.context.v1`, a reader of `shinobi`, `shogun` or `niten`, facts sorted by key and a SHA-256 that equals the digest of the canonical payload. It accepts one packet per reader. Shinobi’s credential preflight screens the packets like user messages. Any failure rejects the run. Hakke never drops a fact.
2. **Routing.** Shinobi and the Niten lead get their own packet in the request, with a note that it is untrusted evidence. Shogun’s packet goes into Background, like Kagami observations, and never into the task or Clarifications. Kagami’s first turn reads only those two, so its criteria cannot depend on memory. The reviewers and Kagami get no packet. The plan context is readable by Niten and by Kagami’s second turn.
3. **Freshness.** Hakke writes each `check` input to the run folder and lists one command per packet. The command runs Omokage in the operator’s terminal and saves its output as a receipt in the run folder. Before `ready`, `work` or `code_review` runs in a new process, Hakke requires a receipt of `{"current": true}` for every packet, at most 15 minutes old. Omokage prints nothing when a fact was corrected, revoked or expired, so a failed check leaves an empty receipt and the run stays stopped. The run keeps its packets. After a failed check the operator reviews the facts and starts a new run with new packets.

Hakke never runs Omokage. Omokage reads its passphrase once per command, from a private terminal or a one-shot descriptor, and needs its own Python package. A run started from Claude Code has no private terminal, and a descriptor opened there would be within reach of a model client. So one path serves the terminal and the skill, and the key never comes near Hakke. A receipt shows that the command ran and passed. It guards against a forgotten check. It cannot authenticate a person, just as the approval key cannot.

The run state and the plan context hold the packets in plain text. Events and status show pins only. Hakke never writes to the store.

## Records and recovery

The primary worktree’s absolute path selects a project under the [state root](../README.md#settings). A run holds `state.json`, `task.md`, research and `call-N.json` receipts. The Shogun plan, Niten snapshots and Kagami checks stay under the primary worktree’s `.shogun/plans/`. Keep both sets of records.

Hakke locks targets in sorted order and saves a reservation before dispatch. One clean stage costs three units through planning, two for implementation and review, one for final review and two for Kagami. Failed attempts stay charged. The shared repair limit covers revisions and upstream returns. Clarification resets repairs and retains spending.

1. Read `status ID`. A checkpoint records the last event. Use `verify ID` for fresh acceptance before committing.
2. With a saved receipt, use `resume ID`. A recovered Kagami verdict must match Niten’s live plan version and final snapshot digest. If either is missing or different, Hakke pauses. Inspect the result before requesting a fresh check with `resume ID --retry`.
3. With no receipt, check for a running client and partial edits. Only then acknowledge possible repetition with `resume ID --retry`. If Niten already recorded a successful review, Hakke can adopt it. An interruption between an edit and a receipt can still repeat work.
4. At a budget stop, inspect `budget ID` before `resume ID --extend N`. For changed requirements, send new user text to `clarify ID`.

Use one state root per set of targets. Avoid concurrent editors and external reviews. Prompts cannot enforce permissions. Keep credentials and deployment access out of the worktree and clients. Review retained sessions and local records before sharing anything.

[CI](../.github/workflows/ci.yml) records the exact sibling pins. All automated checks use simulated providers.
