# Trạng thái dự án — 03/12/2026

## Device & desktop development checkpoint

- Device Registry: migration-devices.sql, owner-scoped registry, one-use pairing hash, 7-day scoped token and 120-second online window, revoke/expiry, no raw source transfer. Gateway and SQL fixture CI successful (run 47148584643).
- Device web preview deployment dpl_7Br3cRZR5H6S3KH66ec23GkbLjNr, https://ai-writing-office-qci8bptpt-hope-1091.vercel.app/devices.html. Build tests passed; actual Cloud migration/feature flag intentionally not applied.
- Desktop: Tauri 2 local assets, CSV and existing Evidence Pack review; restricted native pair/heartbeat/disconnect only, token memory, no filesystem or shell plugin. Windows build workflow run 47149065117; check its live job status and artifact before calling an installer available. No signed installer or clean machine acceptance claim.
- Production remains dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs, unchanged. No cloud data/credential change, no Ollama.


## Account quota + PDF + DAG integration development checkpoint

- PDF text extraction in resource-limited POSIX subprocess, pypdf pinned; no OCR or encrypted PDF support.
- Account-scoped AI gateway through existing `/api/cloud` session, expiring approval and owner allowlist. Atomic D1 request ledger code + migration and SQLite fixtures; migration not applied to Cloudflare, no deployed Worker auth claim. No live keys. Default disabled.
- Local 12-role DAG template performs three deterministic preparation steps and pauses before external AI, exports status without checkpoints or source content. No live device sync.
- Preview replaces operator token UI with account-scoped route; previous production remains unchanged. See CI and Vercel logs for test status.


## Current verified checkpoint: local evidence + durable DAG primitives

- Development head before this milestone: `ba5e1a8a421cd8072e674f9f8d3a04f4c3350406`, branch `hybrid/source-stabilization-v30`.
- Production observed READY: `dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs`, `https://ai-writing-office.vercel.app/`. Its metadata supplies no Git SHA. No deployment was created/promoted in this milestone.
- GET `/api/ai-live` returned HTTP 200, `enabled:false`, `freeOnly:true`. No live AI task was sent. No AI credential/allowlist names were present in the environment inventory; only names/scopes were inspected.
- 126 older pinned public assets verify offline. This is not proof of parity with latest production. Six files in the older source inventory are missing; cloud.py/requirements/vercel.json differ. Latest source inventory and environment-name audit: `baseline-audit-20261203.json`.
- Cloudflare metadata confirms existing `ai-writing-office-api-preview` Worker and `ai-writing-office-preview` D1. Deployed source, bindings and authenticated operation remain unverified; no Cloudflare resources/data changed.
- Implemented runnable POSIX local evidence CLI, bounded read-only folder capability, CSV Decimal summaries with SHA256/record/column/split, JSON export, SQLite DAG dependency scheduling, owner predicates, leases, checkpoint/resume, idempotency and approval hold. See `LOCAL_ENGINE.md` and `MILESTONE_LOCAL_EVIDENCE.md`.
- This is a development library/CLI, not a connected desktop or cloud service. External DAG tasks fail closed. Existing 3D/public assets are unchanged. No Windows support/installer claim.
- Router foundation no longer switches providers after ambiguous 408/500/502/504 failures. Existing real adapter tests still use fixtures.
- CI now verifies committed assets offline; it does not recover from the moving production website or auto-commit assets.

## Historical recovery baseline (retained for checksum provenance)

Production baseline: dpl_5SEgzKWUrCg4kpyGGyoaFkG6qcik (READY). GitHub base: ui/galaxy-contrast-20261203 at b1e823da45fc83fa4e058fd3b553dda90f42518e. This branch is a recovery and development branch, not a production release.

- Vercel: 22 public UI assets have verified SHA1/size in production build logs; 99 additional assets were verified by the existing hydration script. Complete private/source archive has not been recovered. The deployment source inventory is recorded separately.
- Existing /api/run: fixed fixture. Existing editorial.py: rule-based source workflow. Cloud gateway exists; end-to-end authentication and D1 operation not reverified.
- Hybrid browser: selected folder/files, CSV/JSON processing, evidence export; no network transmission by default. Desktop agent and two-way task sync not implemented.
- Dual API router foundation is test-only until adapters, authentication, account-specific free-model allowlist, checkpoint and UI integration are reviewed.
- No Ollama; use approved external APIs for inference. Keep journalism and scientific workflows.
