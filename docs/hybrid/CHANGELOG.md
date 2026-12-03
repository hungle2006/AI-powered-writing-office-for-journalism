# Changes

## Hybrid Device & Windows preview
- Added D1 device registry source, single-use pairing, token expiry, owner revoke, status-only heartbeat and gateway tests.
- Added web device management and Tauri 2 desktop local picker / evidence review / restricted connection command.
- Triggered Windows NSIS x64 workflow; no installer or signing claim without artifact and acceptance. No production or Cloud migration changes.


## 2026-12-03 — Local evidence and durable DAG milestone (development)
- Audited current production deployment, source inventory, environment names/scopes and existing Cloudflare resource metadata; retained historical pinned manifest separately.
- Added bounded read-only POSIX folder grants, inventory, CSV Decimal Evidence Packs and actual private JSON CLI export.
- Added local transactional SQLite DAG primitives, input-aware idempotency, owner predicates, fan-out/fan-in, fenced leases, checkpoint/resume, attempt budget and human-review hold. External work remains blocked.
- Fixed ambiguous-error fallback in the foundation router and added regression fixtures.
- Added local engine/AI safety CI; removed production hydration and write permissions from recovery validation; added offline source packaging.
- Added npm lock and updated fflate 0.8.2 to 0.8.3 after npm audit reported GHSA-px8p-9vwx-vf98. Preserved public production bundle/assets.
- No live inference, data transfer, resource/credential changes, Windows installer, new Vercel project or production promotion.

## Source stabilization (development)
- Recorded production deployment inventory and 22 published UI checksums.
- Added explicit checksum-verified recovery and offline verification command.
- Added provider-neutral dual-slot API router and unit tests with fake adapters.
- No production deployment, provider calls, or credential changes.
