# Hakke · Design and recovery

Hakke advances one foreground run across trusted Git worktrees. The [CLI](integration.md) owns checkpoints. Each sibling decides its part. The user owns permissions, scope and approval. See the [flow](../README.md#how-it-works).

## What carries forward

1. **Research.** Claude returns English renderings, findings and local excerpts. Hakke compares each excerpt with Shinobi’s `read` reply after normalizing whitespace. Shinobi seals the brief and hands it to Shogun only when no blocking gap remains.
2. **Planning.** Shogun drafts and reviews the plan. Hakke reads ordered, distinct `## Stage N: title` headings outside fenced examples. A human must approve this version.
3. **Approval.** The key hashes the Shogun review ID and digest, plan path, original turns, targets, stage order, requested model settings and the bytes of the plan, context, task, settings, Shinobi report and evidence. It checks consistency. It cannot authenticate a person. Shogun must still report `reviewed` at approval and at Niten start.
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

## Records and recovery

The primary worktree’s absolute path selects a project under the [state root](../README.md#settings). A run holds `state.json`, `task.md`, research and `call-N.json` receipts. The Shogun plan, Niten snapshots and Kagami checks stay under the primary worktree’s `.shogun/plans/`. Keep both sets of records.

Hakke locks targets in sorted order and saves a reservation before dispatch. One clean stage costs three units through planning, two for implementation and review, one for final review and two for Kagami. Failed attempts stay charged. The shared repair limit covers revisions and upstream returns. Clarification resets repairs and retains spending.

1. Read `status ID`. A checkpoint records the last event. Use `verify ID` for fresh acceptance before committing.
2. With a saved receipt, use `resume ID`. A recovered Kagami verdict must match Niten’s live plan version and final snapshot digest. If either is missing or different, Hakke pauses. Inspect the result before requesting a fresh check with `resume ID --retry`.
3. With no receipt, check for a running client and partial edits. Only then acknowledge possible repetition with `resume ID --retry`. If Niten already recorded a successful review, Hakke can adopt it. An interruption between an edit and a receipt can still repeat work.
4. At a budget stop, inspect `budget ID` before `resume ID --extend N`. For changed requirements, send new user text to `clarify ID`.

Use one state root per set of targets. Avoid concurrent editors and external reviews. Prompts cannot enforce permissions. Keep credentials and deployment access out of the worktree and clients. Review retained sessions and local records before sharing anything.

[CI](../.github/workflows/ci.yml) records the exact sibling pins. All automated checks use simulated providers.
