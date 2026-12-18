# Kurama · AI Solution Factory

*Nine Skills. One Intelligence.*

Give Kurama a DevOps task in Claude Code or the terminal. It gathers evidence, prepares a plan for your approval and coordinates the work through independent acceptance. The nine skills describe the full roadmap. This release covers the six engineering projects, including Kurama.

[Local setup](#local-setup) · [Claude Code](#use-in-claude-code) · [Terminal](#use-in-a-terminal) · [Design and recovery](docs/design.md) · [Tests](#test)

[Hakke](hakke/) is Kurama’s built-in Python orchestration engine. It coordinates five separate checkouts, records progress, and decides which stage should run next. It has no language model of its own. Tengu runs separately when you request an optimization review.

| Stage | Owner | Default profile |
| --- | --- | --- |
| Research | [Shinobi](https://github.com/killabayte/shinobi) | Claude Opus 5.5 xhigh with the official Exa plugin |
| Plan and review | [Shogun](https://github.com/killabayte/shogun) | Claude Opus 5.5 high + Codex Astra 6.3 xhigh |
| Implement and review | [Niten](https://github.com/killabayte/niten) | Claude Opus 5.5 high + Codex Astra 6.3 xhigh |
| Acceptance | [Kagami](https://github.com/killabayte/kagami) | Codex Astra 6.3 max, two turns in one new thread |
| Independent optimization | [Tengu](https://github.com/killabayte/tengu) | Separate frontier policy and budget, manual launch |

These are the requested profiles in [models.json](models.json). Check access in your clients before a live run. Tengu maintains its own [frontier configuration](https://github.com/killabayte/tengu/blob/main/frontier.json).

## Local setup

Use Python 3.10+, Git, macOS or Linux, and authenticated Claude Code and Codex CLIs. The Python code uses the standard library. Keep six trusted checkouts side by side. Choose a folder separate from the projects you will work on. If a checkout already exists, keep it and check the revision before testing.

```sh
git clone https://github.com/killabayte/shogun.git shogun
git clone https://github.com/killabayte/niten.git niten
git clone https://github.com/killabayte/shinobi.git shinobi
git clone https://github.com/killabayte/kagami.git kagami
git clone https://github.com/killabayte/tengu.git tengu
git clone https://github.com/killabayte/kurama.git kurama
python3 shinobi/install.py
python3 kurama/install.py
python3 kurama/kurama.py doctor
```

Shinobi's installer checks the official Exa plugin and installs it if missing. Complete authentication in Claude Code. Kurama's installer only links the Claude Code skill into the active configuration. It refuses to replace an unrelated installation. Keep the checkouts in place. Run the same installer with `--uninstall` to remove its link.

The doctor checks paths, local CLI discovery, Exa registration and the Codex catalog. A passing check does not certify provider permissions, model access or Exa login. Use a disposable project without production credentials for your first live run. The shipped tests simulate provider responses.

### Upgrading from Murakumo

Update the remote in your existing checkout with `git remote set-url origin https://github.com/killabayte/kurama.git`. Keep the checkout in place if other tools refer to it. Run `python3 install.py` from the updated checkout for `/kurama`. Existing `/murakumo` links and `python3 murakumo.py` still work. You can explicitly remove an old link with `python3 install.py --legacy --uninstall`.

Kurama reuses a single existing state directory. If both `kurama` and `murakumo` exist under the state root, set `KURAMA_HOME` to the intended one. The new `KURAMA_HOME` and `KURAMA_FAMILY` variables take precedence over their `MURAKUMO_*` equivalents. Finish active work before updating checkouts.

## Use in Claude Code

Open a trusted Git worktree. Start a fresh Claude Code session after installation.

```text
/kurama Add a staging readiness probe. Keep production unchanged.
```

Kurama collects the request and available corrections, runs research and planning, and stops for approval. Review the proposed stages and assumptions. Approve the specific plan in a fresh message or request changes. The Claude Code skill can run the CLI commands on your behalf. The CLI also works directly if the outer client restricts subprocesses or long-running work.

## Use in a terminal

To use the short command, run `python3 install.py --cli` from the Kurama checkout and include `~/.local/bin` in your PATH. Then run `kurama doctor` or `kurama --help` from any directory. The optional CLI installer is independent of the Claude Code link. Remove it with `python3 install.py --cli --uninstall` using the same Python interpreter and checkout.

The commands below also work without installation. From the target worktree, set M to the absolute path of the CLI.

```sh
M="$HOME/projects/kurama/kurama.py"
python3 "$M" run --max-calls 20 <<'TASK'
Add a staging readiness probe. Keep production unchanged.
TASK
```

Read the research report and `plan.md` in the directory returned as `plan`. Only after approving the plan, set `ID` and `KEY` to the returned `id` and `approval_key` and run the following commands.

```sh
python3 "$M" approve "$ID" "$KEY"
python3 "$M" implement "$ID"
python3 "$M" status "$ID"
python3 "$M" budget "$ID"
```

The approval command records the decision and stops. Implementation also performs final review and independent acceptance. A recorded success requires **phase done and verdict PASS**. The result field points to a Markdown report. A zero exit code alone can mean that the next step needs your approval.

| Command | What happens |
| --- | --- |
| `doctor` | Inspect local dependencies without generating tokens |
| `run` or `plan` | Read stdin, run through plan review and stop for approval |
| `research` | Stop after the sealed brief. Resume to plan |
| `list` / `status ID` | Find runs or read the latest saved checkpoint |
| `approve ID KEY` | Bind a human decision to one reviewed plan |
| `implement ID` | Advance approved work through Niten and Kagami |
| `verify ID` | Check an already complete Niten result. Stop before any repairs |
| `clarify ID` | Append user text from stdin, invalidate the approval and replan |
| `resume ID` | Continue from a checkpoint, respecting all gates |
| `budget ID` | Show model call reservations and available usage |
| `optimize` | Open an interactive Tengu review outside the delivery workflow |

Use `--turns` with a JSON array of user messages on stdin to preserve ordered corrections. Repeat `--repo PATH` for additional authorized targets. `--local` limits Shinobi's research to local sources. It still requires the enabled Exa plugin and a hosted model. Other agents retain their configured access.

## Costs and recovery

The default ceiling is 32 orchestration call units and three automatic repair rounds per task scope. Set `--max-calls N` and `--max-repairs N` at creation. A straightforward one-stage run reserves eight units. Kagami reserves two for its two turns. Calls to tools inside a model session and the surrounding Claude conversation are outside this count. This is a limit on dispatched turns, not a currency cap. Usage estimates cover only telemetry available from the clients.

After an interruption use status first. If an output was saved, resume reuses it. If execution is uncertain, inspect the worktree and any remaining processes before `resume ID --retry`. After a budget stop use `resume ID --extend N` to add units. A fresh clarification resets the repair count and preserves spending. Resume never rolls back files. See [design and failure modes](docs/design.md).

## Test

```sh
cd kurama
python3 -m unittest discover -s tests -v
TEST_FAMILY="$PWD/.." python3 -m unittest discover -s tests -v
```

The first command runs isolated tests and skips integration cases unless TEST_FAMILY is set. The second also exercises all five trusted sibling checkouts. The tests substitute local Claude and Codex executables and use disposable Git worktrees. No provider account is required for these tests.
