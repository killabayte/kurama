Verdict: NO-GO

One line of Kurama has to change before release. Everything else held up, in every merge order the plan allows.

Repository paths are relative to `repos/` on the branch under review. `tools/`, `logs/`, `wt/`, `s2/` and `claude-code-docs/` are relative to the reviewer’s working folder. Every run used Python 3.9.6 and simulated clients.

## Blocking

1. **The new excerpt check (S2) compares bytes, so a harmless whitespace difference throws away the research call.**
   - **Problem.** `kurama/hakke/clients.py:188` requires the researcher's copied excerpt to equal Shinobi's `read` reply exactly. A mismatch becomes "Evidence rejected" (`kurama/hakke/engine.py:183-184`) and the run stops at `needs_input`. The only way on is `resume ID --retry`. That buys a second research call with a byte-identical prompt (`cmp s2/prompts/01.txt s2/prompts/02.txt`), so the researcher never learns what failed and can fail the same way again.
   - **Evidence.** `tools/s2fix.sh` runs real Shinobi with a simulated researcher on a five-line file that has trailing spaces on one line and one blank line.

     | The researcher's copy | Candidate | With the fix |
     | --- | --- | --- |
     | Exact | researched | researched |
     | Trailing spaces dropped | rejected | researched |
     | Range ends on a blank line, copied "without a final newline" | rejected | researched |
     | One indented line, copied without its indentation | rejected | researched |
     | Wrong lines (range shifted by one) | rejected | rejected |

   - **Why it is plausible.** The prompt and the check contradict each other. `clients.py:166-167` asks for the excerpt "without line numbers or a final newline", but Shinobi joins the lines with newlines (`shinobi/skills/shinobi/scripts/sources.py:106`), so a range that ends on a blank line ends with one. Trailing whitespace is easy to lose in a copy, and a read-only count over 40 Git repositories on this machine found it in 23 of them (80 of 4,852 text files). A range may run to 120 lines (`clients.py:165`). How often the real model slips is my estimate, not a measurement, because paid calls were out of scope.
   - **Smallest fix, no added lines.** Compare without whitespace at `clients.py:188`:

     `if result[f"L{i}"]["excerpt"].split() != row["excerpt"].split():`

     A wrong range is still rejected and `test_changed_excerpt` still passes. The patched copy in `wt/kurama-fix` passes 28 of 28 with sibling mains and with all follow-ups. Reword "equal" and "exact" in `kurama/docs/design.md:7`, `kurama/docs/integration.md:29` and `kurama/improve/IDEAS.md:12`. Add the fix as a new commit and do not amend cac8011, because three sibling branches pin that commit. The alternative by removal is to drop the comparison and the `excerpt` field and leave S2 open.

## Non-blocking

- **Merge order (question 2).** The plan in `REVIEW.md` works, with one condition to write down. Safe before Kurama: Niten e393414, Shogun fc6085b and Shinobi's first commit 7e9f4fc. Only after Kurama: Kagami 2afb8c8, Tengu 2b5c71c and Shinobi's second commit 67ae770. Kagami and Tengu break Kurama main loudly. Shinobi's second commit breaks it silently: Kurama main slices `SKILL.md` between `## 3.` and `## 4.`, and that slice shrinks from 261 words to a 25-word pointer that no longer carries "Never send code, user prompts, file paths ...". No test notices. The Shinobi branch holds both commits, so merge 7e9f4fc alone first, or the whole branch after Kurama. `kurama/docs/release.md:7` should name Shinobi next to Kagami and Tengu.
- **Pins (question 2).** Consistent. Kurama's CI pins equal the five sibling mains. Shinobi, Kagami and Tengu pin Kurama at cac801105db21644bab28f605cb10ec64d12442f, the candidate head. Keep that commit reachable (no squash or rebase) until the owner moves the pins.
- **`/kurama` skill (question 5).** It can still run the CLI, send turns and stop for approval, because Bash and Read are not denied. Two details:
  - Claude Code applies `disallowed-tools` only "for the rest of that turn" (`kurama/skills/kurama/SKILL.md:5`, `claude-code-docs/skills.md:429`). After the approval stop the instructions persist and the block does not. That is fine for an honest model, but it is not a guarantee.
  - `SKILL.md:12` says "For long commands, wait for the background process". The four siblings with long commands tell Claude to start them in the background (for example `shogun/.claude/skills/shogun/SKILL.md:13`). A foreground Bash call times out after 2 minutes by default and 10 at most (`claude-code-docs/env-vars.md:194-196`). Use the siblings' wording.
- **Items (question 3).** K9, K13, K14, K16, S3, S12, S13, T3 and T4 are done and none is over-built. K7 is correctly left open (`kurama/improve/IDEAS.md:11`). S2 is done but too strict (Blocking 1). K14 escapes all non-ASCII text in the Background note, not only the two line separators (`kurama/hakke/engine.py:204`). That is acceptable.
- **Decisions (question 4).** I agree with all of them.
  - `models.json` stays. Kurama starts two Claude roles itself and must pass explicit profiles to Shogun, Niten and Kagami, whose own defaults differ (Astra 6.2 in Shogun and Niten). The difference is recorded in `kurama/improve/research/cycle-0/README.md:17`.
  - The approval key is unchanged from main (`kurama/hakke/engine.py:18-27`): review ID and digest, plan path, repositories, profiles, turns, stages and six file hashes.
  - N11 adds four lines. Its two values equal Kagami's by construction (`niten/skills/niten/scripts/niten.py:518-522`, `kagami/skills/kagami/scripts/kagami.py:567`).
  - K13 behaved correctly in every replay (see the checks).
  - The Murakumo aliases are small, and Shinobi main's CI still checks out `killabayte/murakumo` (`shinobi/.github/workflows/ci.yml:43` on main), so the old name was public. One more release is reasonable.
  - `optimize` works as documented. See the first idea.
- **Shinobi follow-up.** `shinobi/improve/README.md:24,54,61,111` still describe Murakumo, the `## 3.` to `## 4.` slice and "Tengu's example" in `make test-callers`.
- **Niten follow-up.** The new caller sentence (`niten/README.md:66`) lists `start`, `review` and `status` but not `stats RUN --json`, which Kurama's `budget` calls (`kurama/hakke/engine.py:74`).
- **Kurama README.** `kurama/README.md:127` tells an upgrader to remove the old command wrapper "with the previous installer". After the update, `install.py --cli` and `install.py --cli --uninstall` both answer "belongs to another installation". Say that deleting `~/.local/bin/kurama` is enough. `kurama/README.md:13` and `kurama/site/index.html:89` ask for Python 3.10+, the five siblings ask for 3.9, and every suite here passed on 3.9.6.
- **Guide (question 7).** `kurama/site/index.html:92-94` clones only Kurama. In an empty folder `doctor --local` then exits 2 with five missing paths. Use the README's six-clone loop.
- **Public sources.** `kurama/hakke/clients.py:190` drops every empty field, so an empty `version` comes back as "shinobi: 'version'" instead of Shinobi's own "Expected nonempty version" (`tools/ext.sh`). Drop only an empty `quote`.

## Ideas only

- Remove `optimize`. It prints a fixed prompt, yet it keeps alive a Kurama to Tengu contract, `test_optimize`, a handoff check in Tengu and a Tengu checkout in three CI files.
- Tell the next research attempt why the last one was rejected. Today the retry prompt is identical.
- A public quote of 401 characters rejects the whole research call (reproduced with `tools/ext.sh`).
- Drop the Murakumo aliases next release (R13): about 14 code lines, 15 test lines and two files.
- Drop the short fallback policy (`kurama/hakke/clients.py:158-161`) once Shinobi's policy file is on main (R7).
- `Task` in `disallowed-tools` is not a documented Claude Code tool name (`kurama/skills/kurama/SKILL.md:5`, `kurama/skills/murakumo/SKILL.md:5`).

## Checks I ran

| Check | Result |
| --- | --- |
| Kurama candidate, `make test` | 28 OK, 20 skipped |
| Candidate with sibling mains, which are Kurama's CI pins (`make test-family`) | 28 OK |
| Candidate with all five follow-ups | 28 OK |
| Candidate with one follow-up at a time (Shinobi, Shinobi 7e9f4fc only, Niten, Kagami, Tengu) | 28 OK each |
| First candidate commit 3111526, isolated suite | 28 OK, 20 skipped |
| Kurama main with sibling mains | 10 of 29 fail (the outdated test double, as `REVIEW.md` says) |
| Kurama main with the Niten or the Shinobi follow-up | The same 10 |
| Kurama main with the Kagami follow-up | 9 fail and 2 errors (`test_blocked`, `test_conflict`) |
| Kurama main with the Tengu follow-up | 11 fail (`test_optimize` added) |
| Sibling suites on `kurama-followup`, other projects on main, Kurama on the candidate | Shinobi 23 OK, family 23, callers 28. Kagami 19 OK, family 19, callers 23 and 28. Tengu 7 OK plus "Six pins, Shinobi reads and Kurama handoff OK". Shogun 21 OK. Niten 13 OK |
| Contracts (question 1) | Every call matches a public entry point on both branches of each sibling. Kurama imports only `tools/exa.py` `require()` and `sources.py` `clean()`, both published in `shinobi/docs/integration.md:36`. Nothing is sliced any more |
| README quick start in a sandbox (question 6) | The skill link, `doctor --local` ready, `run --local` stops at `awaiting_approval` (3 units), `approve`, `implement` ends `done` with PASS (8 units), and the result card exists |
| Launchers | `run.py` through the skill link and the `--legacy` link, `murakumo.py` and the `--cli` link all print "Kurama 1.0.0" |
| K13 replay, `tools/k13.sh` | With Niten's follow-up: an unchanged result replays PASS without a second Kagami call, a result changed and approved again by Niten pauses, and `resume --retry` runs a fresh check. With Niten main: every recovered receipt pauses, as `kurama/docs/release.md:6` says |
| Guide in headless Chrome over HTTP | No console messages and no script errors. Only `assets/kurama.webp` is missing, as intended. Both walkthrough paths, the approval gate, restart and back work. Units read 1, 3, 3, 6, 8, plus 3 after a clarification, which matches the engine. No overflow at 390 px |
| Links | Every relative link and anchor in the README, docs, improve and site files resolves. Only the two intended images are missing |
| Claude Code behaviour | Taken from the live documentation on 2026-12-18. Copies are in `claude-code-docs/` |
| Safety | The guard that would log a real `claude` or `codex` call never fired. The six repositories are clean and have no remote |

Not checked: hosted CI, real model behaviour, external URLs, and whether the pinned commits exist upstream.

Two notes on my own traces. My detached worktrees under `wt/` are registered in the six repositories; delete `wt/` and run `git worktree prune` to remove the entries. The documentation helper first saved its page copies in the session scratchpad, outside this folder, and I moved them into `claude-code-docs/`.

## Sizes

Tracked Python lines plus Niten's `install.sh`, symlinks counted once. My counts equal the implementer's.

| Project | Code | Tests |
| --- | ---: | ---: |
| Kurama | 980 to 914 | 458 to 454 |
| Shinobi | 841 to 841 | 542 to 540 |
| Shogun | 1272 to 1272 | 652 to 652 |
| Niten | 704 to 708 | 388 to 393 |
| Kagami | 776 to 768 | 389 to 377 |
| Tengu | 475 to 457 | 175 to 165 |

Hakke itself went from 883 to 858 lines. The drop is real: Kurama's Python bytes fell from 64,932 to 62,567, and only two prompt lines grew past 120 characters. Niten's nine added lines are the two result fields and their test. I found no unearned growth. Outside code, Kurama gained a 322-line guide in `site/`, 71 lines of improvement records and an 8-line release note.
