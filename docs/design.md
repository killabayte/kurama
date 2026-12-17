# Musubi V1 · Design and recovery

Musubi coordinates a single foreground task across trusted local Git worktrees. The CLI owns state transitions. Skills own domain decisions. The caller owns permissions, credentials and the decision to implement. The original user message and later corrections travel as data. Model outputs cannot directly choose another command, approve a plan or expand the list of repositories.

```mermaid
flowchart TD
    S[Shinobi] --> P[Shogun]
    P --> A{Approve plan?}
    A -->|Clarify| S
    A -->|Yes| N[Niten]
    N -->|Final review passes| K[Kagami]
    K -->|Implementation defect| N
    K -->|Plan defect| P
    K -->|Research gap| S
    K -->|Conflict or blocked| H[Pause for user]
    K -->|Pass| D[Acceptance report]
```

## Boundaries

| Boundary | Evidence required |
| --- | --- |
| Shinobi to Shogun | Sealed brief, pinned source excerpts, original turns and zero blocking gaps |
| Shogun to user | Current reviewed plan with ordered, distinct stage headings |
| User to Niten | Explicit approval key and matching current Shogun review |
| Niten to Kagami | Verified stage and final snapshots with no external source drift |
| Kagami to done | PASS with evidence for every numbered criterion, unchanged snapshot and approved inputs |

The two Claude leads run through print mode with structured outputs. Musubi passes the Shinobi output through the existing init, read, seal and handoff commands. It invokes the existing Shogun draft and review helpers. It runs one Niten executor per stage or repair and gives the native Niten reviewer the collected evidence. Kagami's own wrapper isolates the first turn from the plan and resumes the exact same Codex thread to inspect the implementation. The CLI never uses agreement between reviewers as a substitute for acceptance.

The stages come from the Shogun plan standard. Only headings in the form `## Stage N: title` outside fenced examples count. An ambiguous or skipped number stops execution. The approval key covers the review ID and digest, exact documents and research evidence, original turns, repository list, stage order and model settings. It is a local consistency check, not authentication. Operator trust is required.

Before starting Niten, Musubi asks Shogun to confirm the live sources again. After that, implementation targets may legitimately differ from the versions read during research. Niten tracks those changes in its own baseline, staged and working snapshots. The static handoff remains pinned throughout. Reviewers can reject foreign changes. Do not concurrently edit files or initiate an external review during a run.

## Routing and recovery

- An implementation defect keeps the existing approval. Claude applies a targeted final repair. Niten reviews the whole result again and Kagami starts a fresh verification. An unchanged defective result cannot silently pass.
- A plan defect adds the Kagami report to the plan background. It never appears as a user clarification. A fresh review and approval are required.
- A research gap starts Shinobi again with the prior gap and original turns. A new plan and approval follow. Existing edits remain on disk when re-entering planning. Check them before approving the replacement plan.
- A blocked verification can be retried after resolving its cause. Conflicting requirements and exhausted repair limits wait for fresh input. Musubi never overrides an upstream request for a human decision or silently accepts a rejected finding.
- A standalone verify command stops after recording the verdict. Resume advances the indicated route.
- The repair limit applies across Shogun, Niten and Kagami. The call unit limit applies across clarifications. There is no automatic increase.

## Durable records

By default the primary worktree's absolute path selects a private directory under `$XDG_STATE_HOME/kurama`, falling back to `~/.local/state/kurama`. Set KURAMA_HOME to place it elsewhere, outside all targets. The original `MURAKUMO_HOME` and the existing `murakumo` state directory are supported. If both default directories exist, select one explicitly with KURAMA_HOME. Keep the same account, state root and checkout paths when resuming.

Each run stores state.json, original task.md, the pinned Kagami model configuration, research records, per-call receipts and successful Markdown reports. The Shogun directory and Niten snapshots stay in their original location under the primary worktree. Musubi refers to those artifacts by path. A status result reflects the last recorded event. A fresh verify command checks current Niten completion before making a new claim.

Before dispatch, Musubi locks all target worktrees in a stable order and reserves call units in an atomic checkpoint. It saves the structured response before advancing the phase. Recovery replays a saved receipt without reissuing the model call. If there is no receipt, the operator must inspect partial effects and acknowledge the retry. When Niten already advanced after a completed review, the engine can adopt that committed result on retry. Abrupt termination between an external side effect and its receipt can leave partial work. No general exactly-once guarantee is possible. Never run two state roots against the same targets.

## Trust and operational limits

- Use trusted, dedicated development worktrees. Provider tools are subject to their normal permissions. The Niten lead requests local edit permission. Shell checks may require separately configured permissions. No automatic grant for arbitrary shell commands. A prompt is not a sandbox. Keep production credentials and deployment access outside the workspace.
- Task text, findings, model responses and local file excerpts may be stored in plaintext or sent to the configured providers. The Shinobi credential filter is best effort. Redact sensitive data before input. Do not share state directories. Clean up related provider sessions and native run artifacts according to retention policy.
- Global options --family and --models must precede the subcommand. Runs persist their family path and model settings. The trusted sibling code itself can change on disk. Avoid updating dependencies mid-run.
- Tengu is separate. The optimize command opens an interactive Claude session with the Tengu pair selected by its launcher. Tengu checks its existing targets, including itself. Its schedule, target set and independent Codex verdict logic remain in that project. Kurama installs no scheduler.
- V1 provides local foreground execution. No autonomous deployment, queue service, dashboard, ticket integration, remote publication, parallel execution or rollback daemon is included.

## Tested integration baseline

| Component | Tested GitHub revision |
| --- | --- |
| Shinobi | [573b83f](https://github.com/killabayte/shinobi/tree/573b83f5a62a1be4e471a087c46312ffafac28a6) |
| Shogun helpers | [a76e534](https://github.com/killabayte/shogun/tree/a76e5341adb183479d2c6c6e2b479c0b766fbd11) |
| Niten helpers | [05043ac](https://github.com/killabayte/niten/tree/05043ace724b67e59af1914848bfa4faf00a889f) |
| Kagami | [5360c76](https://github.com/killabayte/kagami/tree/5360c763edb0bb627520c2653f75b37b6578f4f6) |
| Tengu | [70c1103](https://github.com/killabayte/tengu/tree/70c1103a488cc4b7a399fcccde98eaa1eb1891bd) |

The integration tests run real Python helpers and disposable Git worktrees. Provider calls are scripted doubles. The Tengu test checks the manual launch contract only. Recheck on a disposable task before relying on a new provider release.
