# Repository cleanup — 2026-12-04

## Baseline and guardrails

- Live domain resolved to `dpl_AjPfptXr2jqokvSAAyjXmAj8k8Xf`, READY; Git SHA `f2c0eb51b221ce55117c326aa5ac85f6ccc13190`.
- Default main was `694f63f0146dbe9ce1612400c7134a9b02893493`, ancestor of the live commit, 104 commits behind.
- Production log confirmed checkout of the exact SHA and offline verification of 142 pinned public assets. Tree inventory: 142 tracked public files; no missing manifest entries or size mismatch.
- Keep all files under web/vercel-office, desktop, backend, services, scripts and tests unchanged. The old authoring sources for 3D/theme/packing are retained where they are still useful for rebuild or tests.
- No production deployment, environment change, database migration, release deletion, artifact deletion or history rewrite is performed by cleanup.

## Removed from the active checkout (48 tracked files)

22 superseded workflows from older milestone branches and seven obsolete web prototype/maintenance directories. The content remains recoverable in the exact pre-cleanup production commit, the current Production branch and older history; no Git object purge.

- `.github/workflows/backend-foundation.yml`
- `.github/workflows/character-factory.yml`
- `.github/workflows/cloudflare-backend.yml`
- `.github/workflows/compact-release.yml`
- `.github/workflows/component-rebuild.yml`
- `.github/workflows/coordinated-motion.yml`
- `.github/workflows/editorial-studio.yml`
- `.github/workflows/foundation.yml`
- `.github/workflows/geometry-preflight.yml`
- `.github/workflows/hair-polish.yml`
- `.github/workflows/integrated-office.yml`
- `.github/workflows/interaction-rebuild.yml`
- `.github/workflows/living-office.yml`
- `.github/workflows/living-studio.yml`
- `.github/workflows/mpfb-foundation.yml`
- `.github/workflows/natural-behavior.yml`
- `.github/workflows/office-visual-qa.yml`
- `.github/workflows/package-vercel-office.yml`
- `.github/workflows/rigged-character.yml`
- `.github/workflows/staff-quality.yml`
- `.github/workflows/surface-integrity.yml`
- `.github/workflows/workflow-motion.yml`
- `web/office-v018/api/editorial.py`
- `web/office-v018/app.mjs`
- `web/office-v018/editor.mjs`
- `web/office-v018/editorial.py`
- `web/office-v018/index.html`
- `web/office-v018/style.css`
- `web/office-v018/test_editorial.py`
- `web/office-v018/test_server.py`
- `web/office-v018/visual-qa.mjs`
- `web/office/app.mjs`
- `web/office/index.html`
- `web/office/style.css`
- `web/production-maintenance/README.md`
- `web/production-maintenance/build_ui.py`
- `web/production-maintenance/ui-manifest.json`
- `web/production-maintenance/ui/hybrid-desk.css`
- `web/production-maintenance/ui/hybrid-desk.mjs`
- `web/studio-editorial/cloud-ui-qa.mjs`
- `web/studio-editorial/visual-qa.mjs`
- `web/studio-surface/app.mjs`
- `web/studio-surface/index.html`
- `web/studio-surface/visual-qa.mjs`
- `web/studio-v019/app.mjs`
- `web/studio-v019/index.html`
- `web/studio-v019/visual-qa.mjs`
- `web/studio-v020/visual-qa.mjs`

## Retained CI

- local-engine.yml — current Python/Node safety, asset checks and package verification.
- hybrid-source-recovery.yml — active manifest verification and source audit.
- windows-desktop.yml — Desktop build, browser fixture checks and installer artifact.
- publish-downloads.yml — trusted immutable build releases.

The first two now also run on main. Previous milestone CI is not a current build dependency; removing it from the active checkout does not erase completed runs or artifacts. Legacy branches remain available; the connected GitHub interface does not expose deletion of branch refs. Do not remove a branch without confirming its unique commits, tags, release and open PR dependencies.

## Rollback

Source: `f2c0eb51b221ce55117c326aa5ac85f6ccc13190` (branch ui/cloud-workspace-polish-20261204). A normal revert of the cleanup commit restores removed files without rewriting history. Website rollback is independent; retain the existing Production deployment and previous working deployment.
