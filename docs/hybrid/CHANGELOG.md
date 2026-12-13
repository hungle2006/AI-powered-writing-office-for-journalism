# P1-B offline Statistics pilot · 2026-12-13

Added opt-in server-side execution for one independent offline Statistics step, with version-bound consent, existing lease fencing and no model dispatch. [Production acceptance](P1B_BACKGROUND_ACCEPTANCE.md) covers the limited pilot.

---

# P1 Unified Harness · 2026-12-10

Added /harness.html, durable workflow DAGs and leases, owner concurrency limits, scoped expiring memory, exact data preview and consent, scientific tool permissions, cancelled-outcome fencing, offline retry and persisted 12-role office badges. Preserved canonical identities, provider vault, legacy workflows and renderer assets. Production acceptance completed 8/8 steps, including one real Gemini call. Added same-tab pause/cancel while dispatch is pending, with late-response version fencing.

---

## V1 candidate — Desktop evidence handoff (04/12/2026)

- Desktop folder research can now preview and explicitly export up to 30 selected excerpts from multiple files as bounded JSON. Stable excerpt IDs, source hashes and locations, no folder handles or unselected text. Revoking/changing selection clears the prepared export and consent. Website and Desktop share the same backward-compatible bundle validator. Export is manual, unencrypted and does not upload, pair or invoke AI. Hash declarations are not source verification.
- Added regression and Windows Edge browser fixture including downloaded JSON round-trip, consent and revocation. Existing device pairing and installer unchanged; no native Windows clean-install, live pairing or Cloud sync acceptance. No production changes.

## V1 candidate — Office saved-task state (04/12/2026)

- Added explicit authenticated snapshot in existing 3D team drawer, validated owner-saved V1 aggregates, per-character badges and selected-role details. Clear on close/hidden/pagehide; no polling, storage, per-frame work or changes to pinned 3D bundle, camera, navigation or palette. Existing replay remains clearly simulated. Reservation/recorded status is not proof of live activity.
- Tests cover malformed/empty aggregate states and real WebGL renderer with mocked summary. Live OAuth/D1 acceptance, per-run progress/streaming, actual animation mapping and local multi-agent event integration remain open. No production changes.

## V1 candidate — local smart editor (04/12/2026)

- Explicit Agent handoff by saved task ID; authenticated read from existing gateway, user consent to local browser copy, fresh project and approval. No cloud decision inherited. Existing local project storage is browser-profile scoped, not account-isolated.
- Bounded manual draft snapshots (8, aggregate 200k characters), compare changed line region, restore, exact local approval content binding, Markdown and passive escaped HTML export. Existing rule-based workflow preserved. No automatic publication, cloud revision sync, real DOCX/PDF export from editor, or live AI acceptance.

## V1 candidate — AI Command Center (04/12/2026)

- Added authenticated owner-scoped aggregate endpoint for all saved V1 tasks, review decisions and 12-role counts, separate from 30-item history. No prompt/draft or other-account data returned. Reservation is explicitly not evidence of live inference.
- Added collapsible Agent history dashboard with validated totals, read-only quota/configuration summary, missing data state and responsive grid. No polling, new migration or AI calls. Existing local research/memory, devices and 3D events remain disconnected. Preview Worker/D1 acceptance still required.

## V1 candidate — public research metadata (04/12/2026)

- Added consent-bound Crossref works and PubMed ESearch/ESummary discovery, fixed HTTPS hosts, no redirects/proxies/retry, bounded JSON and query size, normalized DOI, registry IDs, access date and response SHA256. Bibliography is explicitly selected and remains separate from verified evidence when transferred to the three-agent pipeline. No invented DOI, full text claim or AI request.
- Offline fixtures cover query approval, normalization, missing DOI, malformed IDs, no retry and pipeline integration. Registry metadata digest protects accidental change, not authenticity of caller-supplied catalogs. No live API acceptance, UI, OpenAlex/arXiv, full-text fetching, independent fact checking or cross-request rate limiter yet; local trusted caller only. Do not expose as public endpoint. No production changes.
- References: https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/ ; https://www.ncbi.nlm.nih.gov/books/NBK25499/ .

## V1 candidate — local agent memory (04/12/2026)

- Added owner-local project namespaces, shared/12-role retrieval scopes, explicit hash-bound save of user notes or selected human-approved local job results, Vietnamese accent-insensitive keyword search, bounded context, logical deletion and 1–90 day retention (default 30). No background worker or external embedding call.
- Multi-agent plans can store explicit stage memory IDs, re-resolve live authorized notes in the outgoing preview, and include them as unverified context subject to exact transfer approval. Revoked/expired notes block later resolution; past drafts, backups and in-flight calls cannot be retracted by deleting a note. Local namespace is not a verified Cloud project. POSIX library only; no UI, Windows, remote sync or production migration.

## V1 candidate — bounded multi-agent pipeline (04/12/2026)

- Added local POSIX DAG orchestrator for Sofia research → Mia draft → Eva critique using the existing verified account gateway and queue. Each stage has an exact consent digest, stable request ID, dependency checkpoint and non-replayable lease. Explicit human approval is still required. Citation checks validate structure only, not facts. Shared approved model references, no new provider routes.
- This is a library integration with injected provider tests; not yet exposed through web/Desktop, not a live multi-agent service, not a LangGraph replacement. Full 12-role execution, parallel scheduling, Windows storage and isolated cloud/provider acceptance remain open. No production changes.

## V1 candidate — human draft review (04/12/2026)

- Owner-bound review of exact persisted draft (SHA-256), explicit approval/rejection/revision request, immutable idempotent decision and timestamp. No publishing, new inference or quota consumption on review. Agent page shows review actions for saved completed drafts. Revision request is a recorded decision; creation of a revised task is manual, not automatic.
- New additive migration requires existing ledger and task migrations. CI fixtures only until isolated Worker/D1 and OAuth acceptance. No production changes.

## V1 candidate — persistent tasks (04/12/2026)

- Explicit opt-in saves task prompt and completed draft in additive D1 table, alongside the existing ledger. Transactional reservation and completion, owner-scoped list/detail, no replay after uncertain result. Reads remain available after provider approval expires. No keys or browser task persistence.
- Migration-ai-tasks.sql requires ledger migration. Existing Worker source has new routes, but deployed Google/HMAC Worker compatibility and D1 transaction semantics must be verified on isolated infrastructure before any deployment. No production migration or provider inference. History is currently limited to latest 30; review approval, retention/delete policy, multi-Agent workflow remain open.

## V1 candidate — shared Agent gateway (04/12/2026)

- Agent page now uses the account-approved catalog and quota, with explicit consent for a single Atlas task. Legacy Agent creation blocked at the Vercel gateway; old history remains read-only. Both settings and Agent share unresolved request IDs in the same tab.
- New draft is only displayed in the current page; ledger tracks status, not draft contents. Durable multi-agent workflow, persisted new task history, Worker-side migration, isolated OAuth and real provider tests remain open. No production deployment, migration or provider request.

## V1 candidate — account AI wiring (04/12/2026)

- Canonical settings page uses Google-session account gateway rather than the operator-token UI. Approved model references only; never expose credentials. Direct operator POST locked in candidate.
- Consent reset on edits, validated slots, unresolved request ID held for status review across tab reload. No automatic replay. Added HTTP adapter policy and client fixture tests.
- Existing Cloud Agent route remains a separate release blocker; no provider calls, remote migrations, OAuth edits or production promotion. Preview authentication still needs isolated configuration. Test results must be verified in CI.

# Changes

## 2026-12-04 · Merge và dọn dẹp theo yêu cầu

- Merge PR #4 tại ea6fa1d; Safety main 47316820301 thành công; Vercel tự triển khai Production READY.
- Xóa nhánh PR đã merge, dọn 5 worktree cùng build/package/probe/log QA; giữ code, tệp upload, dữ liệu, Preview, bản Desktop và rollback.
- Cập nhật tài liệu để phân biệt merge checkpoint đã đạt với các gate V1.0 Official chưa hoàn tất.


## 2026-12-04 · Một Agent và ba provider Free Only

- Nối thư viện một Agent với account gateway, consent SHA, giữ lượt thực thi bền vững và duyệt bản thảo đúng hash; 13 integration test dùng HTTP giả.
- Kiểm tra lại phê duyệt/hạn/khóa trước mỗi primary hoặc fallback; thêm 4 ca hồi quy.
- Mẫu và checklist Gemini/Groq/OpenRouter Free giữ mọi cờ tắt; không tự tạo khóa hoặc gọi provider.

## 2026-12-04 · D1 isolated acceptance và nguồn renderer

- Probe có guard database identity chạy module Worker/quota/device thật qua remote D1; 27 kiểm tra đạt, database disposable đã xóa.
- Audit build 3D lặp lại, hashes nguồn/lock/12 nhân vật; giữ bundle và ghi rõ drift.
- Cập nhật merge/release gates, Preview Cloud503, phạm vi cấu hình và mô tả Desktop theo bằng chứng.


## 2026-12-04 · Checkpoint nghiệm thu V1.0

- Kiểm tra palette WebGL ngày/đêm desktop/mobile và giữ kiểm tra hoạt ảnh giọt nước.
- Phân biệt trạng thái cấu hình Free Only, sổ quota và quota trống trong AI theo tài khoản.
- Thêm xuất HTML tĩnh và CSV từ Evidence Pack đã duyệt.
- Kiểm thử chạy lại migration quota/thiết bị trên SQLite, giữ nguyên dữ liệu mẫu.


## 2026-12-04 — Unified Preview and authenticated build downloads

- Merged UI Preview aa25971 and readiness04d1418 with both histories retained; PR3 supersedes PR2.
- Recovered exact deployed Google/HMAC gateway source (SHA170274b28ee948f6ba5c2a55324d2b55588b66aac) and restored its google-auth dependency, then added authenticated download catalog without changing existing identity scope/configuration.
- Added Cloud Desktop shortcut and responsive Download center for actual Releases, Actions files, expiry/checksums and build status.
- Windows artifacts now carry version/commit/SHA256 metadata and publish immutable prerelease assets through a separate restricted job. General publisher watches all workflow names after default-branch adoption.
- Active reviewed asset pins now support intentional UI overlays; historical Production pins remain unchanged. Verified Git-built Preview and Windows Edge Download fixture; packaging/publication tracked separately.


## 2026-12-04 — readiness and reviewed evidence export (development)

- Audited live branch/deployment metadata, Worker bindings/schema and latest Windows artifact; corrected stale acceptance claims.
- Wired account/device dispatch in canonical Cloud source; HTTP integration tests preserve disabled defaults, owner isolation and cookie/origin boundaries.
- Disabled legacy unguarded graph live paths; restricted fallback to 429, rejected paid OpenRouter and incomplete/oversized responses; validated tasks before quota reservation.
- Added actual DOCX/Markdown/LaTeX/BibTeX local evidence-note export with exact content acknowledgement and provenance.
- Replaced missing web build entrypoint with offline pinned asset verification; recovered three UI source files by exact hash. Excluded untracked private files from packages; added SHA256 manifest.
- Broadened safety CI to working branches and relevant pull-request paths; added package and HTTP/graph regression checks.
- No live inference, remote migration, provider/identity configuration change or Production promotion. Release gates remain open.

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

## P1-A checkpoint

Unreleased P1-A: feature-gated tool suggestions, checkpoint assessment, bounded offline execution and append-only plan history. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).
