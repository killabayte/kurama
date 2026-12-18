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

## Merge order

1. You can safely merge Niten `e393414`, Shogun `fc6085b` and Shinobi `7e9f4fc` before Kurama. This first Shinobi commit adds the policy file.
2. Merge Kurama. Keep `cac8011` reachable until Shinobi, Kagami and Tengu move their CI pins.
3. Only after Kurama, merge Kagami `2afb8c8` (removes `--config`), Tengu `2b5c71c` (removes the launcher) and Shinobi `67ae770` (replaces the policy in `SKILL.md` with a pointer).

The Shinobi branch contains both commits. Merge `7e9f4fc` alone first or the whole branch after Kurama. Earlier Kurama versions would silently send only the pointer to the researcher.
