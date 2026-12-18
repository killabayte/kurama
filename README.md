[![Kurama field guide](media/kurama-cover.webp)](https://killabayte.github.io/kurama/)

# Kurama · AI Solution Factory

*Nine Skills. One Intelligence.*

Give Kurama a DevOps task in Claude Code or the terminal. It gathers evidence, prepares a plan for your approval and coordinates the work through independent acceptance. Nine skills describe the roadmap. This release covers the six engineering projects, including Kurama.

[Interactive guide](https://killabayte.github.io/kurama/#walkthrough) · [Offline guide](https://github.com/killabayte/kurama/archive/refs/heads/gh-pages.zip) · [Quick start](#quick-start) · [Settings](#settings) · [Recovery](docs/design.md) · [Integration](docs/integration.md)

## Quick start

Use macOS or Linux, Git, Python 3.9+ and signed-in Claude Code and Codex clients. Keep the six trusted clones together, outside the projects you change. From an empty folder run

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
| `researched` | Read the sealed brief. Use `resume ID` to plan. |
| `awaiting_approval` | Review the plan. Use `approve ID KEY` or send a correction on stdin to `clarify ID`. |
| `ready` | Start the approved work with `implement ID`. |
| `needs_input` or an interruption | Read `status ID` and inspect partial changes before retrying. |
| `done` with `PASS` | Read the Markdown card at `result`. Acceptance covers the recorded snapshot. |

Check before you commit. `verify ID` checks a complete result again and stops before repairs. A zero exit alone can mean Kurama is waiting for approval.

## Settings

| Stage | Requested profile in [models.json](models.json) |
| --- | --- |
| Shinobi research | Claude Opus 5.5 · xhigh |
| Shogun plan and review | Claude Opus 5.5 · high + Codex Astra 6.3 · xhigh |
| Niten implementation and review | Claude Opus 5.5 · high + Codex Astra 6.3 · xhigh |
| Kagami acceptance | Codex Astra 6.3 · max, two turns in one new thread |

| Option | Effect |
| --- | --- |
| `--family PATH` or `KURAMA_FAMILY` | Parent of the sibling clones. Defaults to Kurama’s parent. |
| `--models FILE` | Use a copy of the manifest for a new run. Put global options before the command. |
| `KURAMA_HOME` | Private state directory outside targets. Defaults to `$XDG_STATE_HOME/kurama` or `~/.local/state/kurama`. |
| `--repo PATH` / `--turns` | Add an authorized worktree per flag or pass ordered user messages as a JSON array on stdin. |
| `--local` or `SHINOBI_OFFLINE=1` | Limit Shinobi to local sources. Hosted models still run. Other stages keep their own access. |
| `--max-calls N` / `--max-repairs N` | Default to 32 call units per run and three automatic repairs per scope. |

One clean stage reserves eight units. Each extra stage adds two. Tool use and your outer conversation are separate. Check `budget ID` before extending a limit. See [commands and exit codes](docs/integration.md).

## Data and safety

- Use dedicated worktrees without production credentials. Review client permissions. The Niten lead requests local edits. No automatic rollback.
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
| [Tengu](https://github.com/killabayte/tengu) | Periodic review of all of the above |

`kurama optimize` prints a local and public review prompt. Start `/tengu` yourself in the family folder. Tengu owns its profile and costs. Nothing runs on a schedule.

## Upgrading from Murakumo

Finish active runs first. Keep the checkout in place and link `/kurama`. This release keeps `murakumo.py`, `/murakumo`, `install.py --legacy`, `MURAKUMO_HOME` and `MURAKUMO_FAMILY`. The `KURAMA_*` names win. Kurama reuses a lone `murakumo` state directory. If both roots exist, select one with `KURAMA_HOME`.

The old CLI wrapper still works. The new installer refuses to replace it. To switch to a link, delete the old wrapper at `~/.local/bin/kurama` and run `python3 kurama/install.py --cli` from the family folder. See the [1.0.0 release notes](docs/release.md).

## Development

- `make test` runs isolated tests. `make test-family` also exercises all five trusted checkouts with simulated clients. Set `FAMILY=/path` to use another folder. [CI](.github/workflows/ci.yml) pins the tested revisions.
- Run `/improve-kurama` in this checkout for the [improvement cycle](improve/README.md).
- Preview with `python3 -m http.server 8000 --directory site`. `make publish-site` publishes the committed guide to `gh-pages`.

[MIT license](LICENSE) · Font licenses for [DM Sans](site/assets/fonts/dm-sans-LICENSE.txt) and [Instrument Serif](site/assets/fonts/instrument-serif-LICENSE.txt)
