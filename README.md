[![Kurama field guide](media/kurama-cover.webp)](https://killabayte.github.io/kurama/)

# Kurama · AI Solution Factory

*Nine Skills. One Intelligence.*

Give Kurama a DevOps task in Claude Code or the terminal. It gathers evidence, prepares a plan for your approval and coordinates the work through independent acceptance. Nine skills describe the roadmap. This release covers the six engineering projects, including Kurama, and optional project memory from Omokage.

[Interactive guide](https://killabayte.github.io/kurama/#walkthrough) · [Offline guide](https://github.com/killabayte/kurama/archive/refs/heads/gh-pages.zip) · [Quick start](#quick-start) · [Settings](#settings) · [Recovery](docs/design.md) · [Integration](docs/integration.md) · [Upgrade](docs/upgrade.md)

## Quick start

Use macOS or Linux, Git, Python 3.9+ and signed-in Claude Code and Codex clients, with Codex 0.145 or later. Keep the trusted clones together, outside the projects you change. Delivery needs five: Shinobi, Shogun, Niten, Kagami and Kurama. Tengu, the periodic review, is optional. So is [Omokage](#project-memory), which you clone only for project memory. From an empty folder run

```sh
for project in shinobi shogun niten kagami tengu kurama; do
  git clone "https://github.com/killabayte/$project.git"
done
python3 kurama/install.py
python3 kurama/kurama.py doctor --local
```

Open a fresh Claude Code session in a disposable target worktree.

> /kurama --local Add a staging readiness probe. Keep production unchanged.

Read the plan and assumptions. Approve that plan in a fresh message or ask for changes. Say when to implement it.

Before implementation, allow the plan's check commands in the target's `.claude/settings.local.json`, for example `"permissions": {"allow": ["Bash(make test)"]}`. The Niten lead runs with `acceptEdits`. A check without a rule stops the run at `needs_input`.

The installer only links the skill under `$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`. Keep the clone in place. Use `python3 kurama/install.py --cli` to link `kurama` in `~/.local/bin` on your PATH. Add `--uninstall` to either command to remove its link.

For public research, install the official Exa plugin with `claude plugin install exa@claude-plugins-official`, enable it and sign in. Run `doctor` without `--local`. It checks paths and plugin registration. Verify model access and authentication separately.

### From the terminal

With the CLI link on PATH, run this from your target worktree.

```sh
kurama run --local <<'TASK'
Add a staging readiness probe. Keep production unchanged.
TASK
```

Read the brief at `report` and the file `plan.md` under `plan`. Only after approval, use the returned `id` and `approval_key` for `ID` and `KEY`.

```sh
kurama approve "$ID" "$KEY"
kurama implement "$ID"
kurama status "$ID"
```

## How it works

[Hakke](hakke/) is Kurama’s built-in Python engine. It chooses the next step and saves progress. It has no model of its own.

```mermaid
flowchart TD
    S[Shinobi gathers evidence] --> P[Shogun drafts and reviews]
    P --> A{You approve?}
    A -->|Clarify| S
    A -->|Yes| N[Niten implements and reviews each stage]
    N --> F[Final review]
    F --> K[Kagami checks the request]
    K -->|Pass| D[Acceptance report]
    K -->|Implementation defect| N
    K -->|Plan defect| P
    K -->|Research gap| S
    K -->|Blocked or conflicting| U[Pause for you]
```

Approval records your decision and stops. Implementation includes final review. Kagami derives criteria before seeing the plan. It then inspects the result and confirms each passing citation against the accepted files.

## Outcomes

| Response | What to do |
| --- | --- |
| `researched` | Read the sealed brief. Use `resume ID` to plan. When `existing` shows an option with `no_change` and `current` both true, it already meets the request with no change: run its check. If it is enough, end the run with `stop ID`. |
| `stopped` | You ended the run before any implementation. Nothing changed and nothing is accepted. `clarify ID` reopens it. |
| `awaiting_approval` | Review the plan. Use `approve ID KEY` or send a correction on stdin to `clarify ID`. |
| `ready` | Start the approved work with `implement ID`. |
| `needs_input` or an interruption | Read `status ID` and inspect partial changes before retrying. |
| `done` with `PASS` | Read the Markdown card at `result`. Acceptance covers the recorded snapshot. Then send `{"rating": N, "change": "..."}`, with N from 1 to 5, on stdin to `rate ID`. |

Check before you commit. `verify ID` checks a complete result again and stops before repairs. A zero exit alone can mean Kurama is waiting for approval.

`retro ID --text` shows what a run did: each visit to a skill in order, the time, the tokens and the cost that a client reported, the repairs and the Kagami checks. `retro ID` prints the same as JSON. It reads saved records and starts no model. An unknown number shows as `?`, not as zero.

## Settings

| Stage | Requested profile in [models.json](models.json) |
| --- | --- |
| Shinobi research | Claude Opus 5.6 · high |
| Shogun plan and review | Claude Opus 5.6 · high + Codex Astra 6.3 · xhigh |
| Niten implementation and review | Claude Opus 5.6 · high + Codex Astra 6.3 · xhigh |
| Kagami acceptance | Codex Astra 6.3 · max, two turns in one new thread |

| Option | Effect |
| --- | --- |
| `--family PATH` or `KURAMA_FAMILY` | Parent of the sibling clones. Defaults to Kurama’s parent. |
| `--models FILE` | Use a copy of the manifest for a new run. Put global options before the command. Kurama accepts Shinobi only at `high`, so change that row in a copy that still says `xhigh`. |
| `KURAMA_HOME` | Private state directory outside targets. Defaults to `$XDG_STATE_HOME/kurama` or `~/.local/state/kurama`. |
| `--repo PATH` / `--turns` | Add an authorized worktree per flag or pass ordered user messages as a JSON array on stdin. |
| `--memory FILE` | Add one Omokage context packet per reader. See [project memory](#project-memory). |
| `--local` or `SHINOBI_OFFLINE=1` | Limit Shinobi to local sources. Hosted models still run. Other stages keep their own access. |
| `SHINOBI_GRAPH=off` | Leave Shinobi's graph tool out of research. The default gives it to the researcher when the Shinobi clone has it. See [design](docs/design.md#existing-options-and-the-graph). |
| `--max-calls N` / `--max-repairs N` | Default to 32 call units per run and three automatic repairs per scope. |

One clean stage reserves eight units. Each extra stage adds two. Tool use and your outer conversation are separate. Check `budget ID` before extending a limit. See [commands and exit codes](docs/integration.md).

## Project memory

Memory is optional. Without `--memory`, Kurama needs no Omokage and works as before.

[Omokage](https://github.com/killabayte/omokage) keeps reviewed project facts in an encrypted local store. In your own terminal, export one context packet per reader. Then name the files when you start a run.

```sh
kurama run --local --memory ~/.local/state/omokage/demo01-shogun.json <<'TASK'
Add a staging readiness probe. Keep production unchanged.
TASK
```

- **Checked without the key.** A packet must be unchanged `context` output for `shinobi`, `shogun` or `niten`, with no expired fact. Kurama checks its fields, limits and SHA-256 digest. Use at most one packet per reader, all from one Omokage scope. Keep the files outside every target repository. Shinobi’s credential screen reads every fact value and source. A bad packet rejects the run.
- **One reader each.** Shinobi and the Niten lead get their own packet in the request. The Shogun planner gets its packet as a planner-only input. Shogun’s reviewer, Niten’s reviewers and Kagami get no packet. Shinobi and Shogun read theirs during research and planning, before you approve the plan.
- **Not copied.** The run keeps the reader, scope, versions, digest and file path of each packet, not the packet. Kurama reads each file again before it sends it and stops if the file changed. Leave the files in place until the run ends. The call receipts and the other run files under `KURAMA_HOME` are private local records. They keep what the models wrote, word for word, so a fact that a model repeats stays there. `status` shows the pins and the pause reason. In that reason Kurama replaces the exact fact values of the packets that the same command read with `[memory]`. When the reason is Shogun's list of findings, Kurama searches only the `detail` of each. The `id` and the `level` of a finding stay as Shogun gave them, also when one of them holds such a value.
- **Bound to approval.** The approval key covers every packet. `status ID` lists reader, scope, versions and digest under `memory`.
- **Checked before building.** `implement`, `resume` and an unfinished `verify` stop before approved work until every packet has a fresh check. After approval, Kurama prints one check line per packet with each report, as plain text on standard error. `status ID` prints them again. Copy each line as shown into a private terminal with Omokage’s Python environment. It asks for your passphrase and saves Omokage’s answer in the run folder. It prints nothing when the check passes. Then follow `next` in the report. Repeat a command only if Kurama refused it for a missing check. Kurama accepts an answer once, for this run step and for 15 minutes. If a check fails, review the facts in Omokage and start a new run with new packets.

Kurama never runs Omokage, never opens the store and never asks for the passphrase. [Design](docs/design.md#memory) explains why. A fact can still reach later steps, because a model can repeat it in the brief, the plan or its evidence. Shogun also gives the planner’s message to its reviewer, so that message can repeat a fact. A plan should cite the original source, not the memory.

## Data and safety

- Use dedicated worktrees without production credentials. Review client permissions. The Niten lead requests local edits. No automatic rollback.
- After you invoke `/kurama` or `/add-skill`, Claude Code denies `Edit`, `Write`, `NotebookEdit`, `Agent`, `WebSearch` and `WebFetch` for the rest of that turn. The skills leave `Bash` available, so shell commands can still change files. A plain reply on a later turn does not renew the restriction. To renew it, start your reply with `/kurama` and give your decision and the existing run ID, or with `/add-skill` and give your decision on the assessment already shown in that session.
- Redact sensitive details. Requests, excerpts and reports may reach providers and remain on disk in plain text. Keep state private.
- Use `list` to find a run. Keep paths and checkouts stable until it finishes. [Recovery](docs/design.md) explains when a retry can repeat work.

## The family

| Project | Role |
| --- | --- |
| [Shinobi](https://github.com/killabayte/shinobi) | Research and evidence |
| [Shogun](https://github.com/killabayte/shogun) | Plan: Opus writes, Codex Astra reviews |
| [Niten](https://github.com/killabayte/niten) | Implement: Opus builds each stage, Astra reviews it |
| [Kagami](https://github.com/killabayte/kagami) | Independent acceptance of the finished change |
| **Kurama** | Runs the whole chain, with your approval of the plan |
| [Omokage](https://github.com/killabayte/omokage) | Reviewed project memory with limited context per skill |
| [Tengu](https://github.com/killabayte/tengu) | Periodic review of all of the above |

Start `/tengu` yourself in the family folder. Tengu owns its profile and costs. Nothing runs on a schedule.

## Development

- `make test` runs isolated tests. `make test-family` also exercises all five trusted checkouts with simulated clients. It runs the memory test against a real Omokage clone when one is present and its `.venv` or `python3` has the `cryptography` package. Otherwise it skips that test. Set `FAMILY=/path` to use another folder. [CI](.github/workflows/ci.yml) pins the tested revisions and requires the memory test.
- To see what a checkout does on four small cases, run `python3 improve/replay.py run --kurama CHECKOUT --arm NAME`: live model calls, never run in CI. `--cap` (45 by default) bounds the call units of all arms together: a job reserves its whole budget before its first call and is not run when the cap cannot cover it. A job builds a project from a sibling's fixture and drives `kurama.py` as an operator would. Hidden checks judge the brief and the result, and the figures come from `retro`. `python3 improve/replay.py compare BASELINE CANDIDATE` gives each result a class, says whether the candidate is a regression, and prints time and cost apart from that verdict. The two may differ in one setting: the Kurama revision, or the one that `--vary LEAF` names. `run --models FILE` gives an arm its own profile and `--trials N` repeats every job. The decision at the end is `do not switch`, `withhold` or `no regression observed`. It can refute a switch and never proves one. The cases are in [improve/cases](improve/cases).
- Run `/improve-kurama` in this checkout for the [improvement cycle](improve/README.md).
- Run `/add-skill REQUEST` in this checkout before you add a capability to the family. It compares the request with [family.json](family.json), the index of the projects, and with the local checkouts. It returns an assessment and changes nothing. After you explicitly approve work for planning, it can also show a Shogun handoff for you to save.
- Preview with `python3 -m http.server 8000 --directory site`. `make publish-site` publishes the committed guide to `gh-pages`.

[MIT license](LICENSE) · Font licenses for [DM Sans](site/assets/fonts/dm-sans-LICENSE.txt) and [Instrument Serif](site/assets/fonts/instrument-serif-LICENSE.txt)
