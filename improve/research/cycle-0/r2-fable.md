Verdict: GO

Final round. Heads checked: Kurama `docs/family-alignment` 891364f, Shinobi `kurama-followup` de119df, Niten `kurama-followup` 05b03a0. Shogun fc6085b, Kagami 2afb8c8 and Tengu 2b5c71c are unchanged. Repository paths are relative to `repos/`. `tools/`, `logs/` and `shots/` are in the reviewer's working folder. Every run used simulated clients. The guard in front of the real clients was never reached.

## Blocking

None. The round-1 item is fixed: `kurama/hakke/clients.py:188` compares `.split()` on both sides. The reproduction with the real Shinobi helper (`tools/s2fix-r2.sh`):

| Researcher's copy of the excerpt | cac8011 | 891364f |
| --- | --- | --- |
| Exact | researched | researched |
| Trailing space | rejected | researched |
| Range ends on a blank line | rejected | researched |
| Indentation lost | rejected | researched |
| Wrong lines | rejected | rejected |

The changed fixture is a real regression test. With the old comparison put back in a copy of 891364f, `test_research_only` fails with "Shinobi excerpt L1 differs from the research". `test_changed_excerpt` passes either way.

## Non-blocking

Nothing needs another commit. One fact for the owner before the push:

- The candidate commits in all six repositories carry this machine's Git author address. Kurama's main has only the GitHub account's address so far (46 commits, all committed by GitHub). The five sibling mains already have both. A squash merge on GitHub keeps Kurama's main as it is.

## Checks I ran

- **Diffs.** Read all of Kurama cac8011..891364f (13 files), Shinobi 67ae770..de119df (`improve/README.md`, 4 lines) and Niten e393414..05b03a0 (`README.md`, 1 line). The code changes are two lines in `hakke/clients.py` and one in `tests/provider.py`. Sizes are flat: Kurama 914 and 454, Shinobi 841 and 540, Niten 708 and 393. No tracked file in the three branches holds a home path or a real email address.
- **187769e** (`tools/ext-r2.sh`). An empty `version` now stops with "shinobi: Expected nonempty version". An empty `quote` is still accepted. A 401-character quote is still rejected (R18).
- **Receipt recovery** (`tools/k13-r2.sh`). With all follow-ups, a matching receipt is reused and a changed result stops before another call. With sibling mains, the older Niten leads to a stop and `resume --retry` completes a fresh check.
- **Docs against code.**
  - `docs/design.md:7`, `docs/integration.md:29` and R6 describe the comparison after whitespace normalization.
  - README wrapper upgrade, step by step in a sandbox home: the old wrapper runs, the installer refuses to replace it, and after deleting it `install.py --cli` links and `kurama --version` prints 1.0.0.
  - The guide's "Copy commands" text, run literally in an empty folder with GitHub URLs rewritten to local copies (`tools/qs-r2.sh`): six clones, skill linked, `doctor --local` ready. I ran it in zsh with all follow-up heads and in bash with sibling mains. The README block is identical to it.
  - `docs/release.md` "Merge order" matches my round-1 results. `cac8011` is an ancestor of 891364f, and the three sibling pins still name it.
  - Shinobi `improve/README.md:24,54,61,111` match `clients.py:157` (the whole `research-policy.md`), `clients.py:114` (the run's `research/` folder), `engine.py:10` and the `test-callers` target. Niten `stats RUN --json` exists (`skills/niten/scripts/niten.py:547-549`), and Kurama calls it (`engine.py:74`).
  - Links: 0 broken relative links or anchors in Kurama (40) and Shinobi (33). Both `REVIEW.md` links resolve.
- **Suites.**

| Suite | Python 3.9.6 | Python 3.14.4 |
| --- | --- | --- |
| Kurama `make test` | 28 OK, 20 skipped | 28 OK, 20 skipped |
| Kurama with sibling mains | 28 OK | 28 OK |
| Kurama with all follow-ups | 28 OK | 28 OK |
| Shinobi `make test` | 23 OK, 1 skipped | 23 OK, 1 skipped |
| Shinobi `make test-family` (Kurama cac8011) | 23 OK | not run |
| Shinobi `make test-callers`, Kurama cac8011 | 28 OK | not run |
| Shinobi `make test-callers`, Kurama 891364f | 28 OK | not run |
| Niten alone | 13 OK, 1 skipped | not run |
| Niten with Shogun main | 13 OK | not run |
| Niten with the Shogun follow-up | 13 OK | 13 OK |

- **Artwork.** Both files are tracked, valid WebP images. `site/assets/kurama.webp` is 1536x1024, as its `width` and `height` attributes say. `media/kurama-cover.webp` is 1280x370 and `README.md:1` points to it. Headless Chrome at 1280 px and 500 px shows the image with no 404 and no console message (`shots/r2-guide-desktop.png`, `shots/r2-guide-500.png`). A 390 px frame has no horizontal overflow. The walkthrough click-through gives the same unit counts as in round 1 with zero script errors. `make publish-site` publishes the whole committed `site/` tree, so the image goes with it (read, not run).
- **Cleanup.** `wt/` and the family link folders are deleted. `git worktree prune` ran in the six repositories. Each lists one worktree, is clean, has no remote and keeps its head. The scripts in `tools/` need those checkouts again before a rerun.
