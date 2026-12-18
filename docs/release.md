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
