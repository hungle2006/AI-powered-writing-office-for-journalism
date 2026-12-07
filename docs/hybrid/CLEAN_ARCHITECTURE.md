# Clean architecture — 2026-12-07

## Baseline and boundaries

GitHub main and Vercel Production were independently verified at `810b6879d6a606cab57330ad0fb3fa8506e1859d`, deployment `dpl_3HPZiLQ2GoVgiNsYx2APmvUKmGh3` READY. The recursive Git tree contained 482 tracked files (34,734,521 bytes), not including Git history. This is an initial cleanup, not a complete semantic dependency audit or a release.

| Location | Responsibility |
| --- | --- |
| web/vercel-office/public | Production HTML/CSS/JS, pinned 3D and assets |
| web/vercel-office/api | HTTP entry points and authenticated gateway |
| web/vercel-office/*.py | Standalone server services and release integrity tooling |
| backend/cloudflare | Worker, D1 migrations, authorization, quota, vault |
| services/local_engine | Local deterministic processing and evidence |
| services/ai | Historical/local AI foundation, not a second live API |
| desktop | Native Windows packaging and local UI |
| web/studio-natural, web/studio-compact, web/galaxy-theme | Authoring and historical build tooling; never independent production deployments |
| scripts, tests | Build, packaging, maintenance, regression tests |
| docs/hybrid | Current and historical engineering evidence |

## Initial implementation

- `web/vercel-office/asset_verification.py` owns safe asset path resolution, checksums, exact inventory, immutable texture validation.
- `build_ui.py` is a thin standalone deployment entrypoint; `scripts/recover_production_ui.py --verify` shares the same implementation. Explicit historical manifests retain subset verification. Recovery remains opt-in and stages files before replacement.
- Regression cases cover exact inventory, missing/duplicate entries, checksum mismatches, legacy size, symlinks, traversal and texture hashes.
- No public bytes, manifest, API paths, provider policy, credentials, OAuth, Worker, D1 migration or desktop release pin changed.

## Do not delete based on duplicate bytes alone

Four exact duplicate groups exist at the baseline: services/ai/office_graph.py and web/vercel-office/office_graph.py; authoring and public hybrid-viewport.css; public and ui/ hybrid-desk.css; public and ui/ hybrid-desk.mjs. These cross authoring, runtime, recovery or standalone deployment boundaries. Prove consumers and packaging requirements before removal. The compatibility patch_account_ai.py and patch_device_gateway.py are historical candidates; the canonical API is already wired. Keep until full reference and recovery checks confirm that removal is safe.

## Next refactor gates

1. Build a complete static and dynamic dependency inventory: HTML/CSS/JS, Python imports, Worker bindings, CI, packaging, asset manifests, dynamic paths and historical recovery commands.
2. Separate historical authoring from active runtime. Never rebuild public/app.mjs from authoring until source parity and visual tests pass (SOURCE_PARITY.md). Consolidate CSS in original cascade order, with mobile/desktop and day/night screenshots.
3. Split api/cloud.py into thin request handling, OAuth, Worker transport and dispatch, keeping cookie, origin, HMAC/OIDC, status and request limits unchanged. Preserve separate Worker-side provider validation and test parity rather than importing across independent deployments.
4. Review test coverage and dependency removals individually; preserve Free Only, manual consent, retry fencing, explicit new request ID, evidence review and local data boundaries.
5. Require exact commit Safety CI, browser regressions and READY Preview; release only after approval. Revert the cleanup commit to restore source. Keep the verified baseline deployment as rollback. Do not delete deployment history or migrate data.

Use the current Vercel dashboard and Git head for release state; earlier dated records in PROJECT_STATUS.md, DEPLOYMENT.md and TASK_BOARD.md are checkpoints, not live status.
