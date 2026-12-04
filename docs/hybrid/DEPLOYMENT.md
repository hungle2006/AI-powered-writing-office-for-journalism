# GitHub / Vercel deployment

## Production hiện hành — 04/12/2026

- Project Vercel: ai-writing-office, team hope-1091.
- Production: https://ai-writing-office.vercel.app/
- Deployment READY: `dpl_AjPfptXr2jqokvSAAyjXmAj8k8Xf`.
- Source: `f2c0eb51b221ce55117c326aa5ac85f6ccc13190` (Cloud UI polish).
- Previous Production rollback: `dpl_7dmzgHx3ZZ55qWDHGsis2nRA4sar`.
- Root directory: `web/vercel-office`; command: `python build_ui.py`; output: `public`.
- Build verifies the active manifest (142 pinned assets), offline. Do not use legacy hydration or patch chains.
- Repository cleanup is source-management only: retain the exact deployed app subtree; no Production redeploy, migration, auth or environment changes required for the cleanup itself.

## Historical deployment records (not the current release instructions)


## Unified source deployment — 2026-12-04

The current integration is PR3, work/unified-downloads-20261204. It combines Preview aa25971 and readiness04d1418; Production Google/HMAC gateway recovery is now verified exactly before route integration. See UNIFIED_DOWNLOADS.md for hashes and release evidence. Historical blockers below describe the prior checkpoint.

Preview dpl_B9mNcwffCdaWMRU9nCxByHUXV5yq was explicitly created in the Vercel UI as Preview from Git70f673b, avoiding an ambiguous API target. It is READY and source-bound; no Production alias was changed. Preview does not receive the existing Production OAuth secrets, and the callback remains fixed to the Production host. Test identity boundaries with fixtures; only test real account login on an explicitly approved Production rollout.

Windows workflow47257234844 has published actual prerelease installer assets and checksums. Generic all-workflow publisher activates after adoption on default main; catalog already lists all public build metadata. Public Release URLs are public, while website listing validates the current Cloud session.

Promote only a reviewed tested integration with user authorization; retain dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs as Production rollback. No Worker/D1/OAuth migration is part of this change. Publishing is separate from promoting the website.


## Checkpoint 04/12/2026

Development base f7f88cfe74d667f0944e60b59016514c7320ee63; working branch work/v1-readiness-20261204. Production remains dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs. Latest read audit: baseline-audit-20261204.json. No Production mutation, OAuth configuration change or D1 migration performed.

Canonical web build now runs `python build_ui.py` inside web/vercel-office and verifies committed pinned assets offline. Do not run archived network hydration in the release path. `python scripts/prepare_offline_preview.py --output build/review-office` packages Git-tracked working-tree sources only and writes source-sha256.json. Run from a clean commit for release provenance. Extra private or generated files are not included. Three missing authoring files were recovered from existing maintenance sources by exact Production SHA1; historical network build is replaced deliberately with offline verification.

`python scripts/audit_production_source.py --baseline docs/hybrid/baseline-audit-20261204.json --strict` fails until reported sources match. Intentional changes and missing historical source still require review. Current cloud.py uses OIDC while deployed Production health identifies Google/HMAC-era behavior; do not replace Production with this checkpoint. Full source recovery was blocked by truncated Vercel file-content output. Preserve archived source and manifest provenance; never reconstruct missing base64 content.

Rollback: Production stays on its existing deployment. For these changes, revert the checkpoint commit on the work branch/PR; no migrations or irreversible writes to reverse. Earlier preserved rollback branch remains ba5e1a8a421cd8072e674f9f8d3a04f4c3350406. Do not force-reset other branches. Preview and CI details are recorded in TEST_REPORT.md as available; no automatic promotion.

Current production observed on 2026-12-03: `dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs`, READY. No new preview or production was deployed for this backend-only local milestone. Existing production URL: https://ai-writing-office.vercel.app/ . Latest metadata does not report a Git SHA. Detailed audit: `baseline-audit-20261203.json`.

Rollback source checkpoint: branch `rollback/v30-before-local-milestone-20261203` at `ba5e1a8a421cd8072e674f9f8d3a04f4c3350406`. No production rollback executed. Keep stable production deployment in place. For development rollback, branch from that checkpoint or revert the milestone commit; never force-reset concurrent work.

Normal validation now uses `--verify` only. CI no longer fetches the moving production site or auto-commits recovered assets. `python scripts/prepare_offline_preview.py --output build/offline-office` assembles committed Vercel sources with offline checksum verification. This is packaging, not proof of source parity/live authentication/visual equivalence. The historical recovery command below remains an explicit manual tool only.

Production baseline: dpl_5SEgzKWUrCg4kpyGGyoaFkG6qcik. This recovery branch is not a release. The manifest contains 22 UI assets, 99 hydration assets (31,719,014 bytes), and five other public source assets, with pinned SHA1. Run `python scripts/recover_production_ui.py --recover` explicitly; then `python scripts/recover_production_ui.py --verify` verifies without network. CI commits only verified public assets to this branch. `python scripts/audit_production_source.py` compares server/build sources and emits paths, not contents. Do not promote until backend parity, auth, 3D and full clean build pass. No secrets may enter this public repo.
