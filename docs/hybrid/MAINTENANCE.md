## Unified Harness boundaries

Keep the role roster, workflow order and 3D renderer responsibilities separate. Preserve historical Jev records but never restore its active transport or reroute old requests to Modal. See [Unified Agent Harness](UNIFIED_AGENT_HARNESS.md).

# P1.1 v2 — đã phát hành, nghiệm thu lõi thành công

Production `0e23e2b` đã READY. Đã xác minh Google login; Local/Clef phân loại và chọn nhân sự; liên kết quyết định → Emma/Cohere; bản nháp và lịch sử sau reload; cổng duyệt buộc xác nhận rồi Áp dụng. Mẫu dịch sau PR #66 đã trả tiếng Anh. Phân tích sâu Atlas bị provider Gemini trả HTTP 503 (`provider_unavailable`), kết thúc review và không tự gửi lại; chưa chứng nhận thành công engine này. Jev trả phí và Modal GPU chưa kích hoạt. Bản nháp vẫn cần duyệt chất lượng.

108 mẫu Clef native và 26 kiểm tra D1 biệt lập là các bộ bằng chứng riêng, không thay thế nghiệm thu ứng dụng. Chi tiết: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md), [P11_AUTHENTICATED_ACCEPTANCE.json](P11_AUTHENTICATED_ACCEPTANCE.json), [P11_RELEASE_CHECKPOINT.json](P11_RELEASE_CHECKPOINT.json).

Bằng chứng v1 được giữ tại [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); checkpoint v2 ở trên là trạng thái hiện hành.

# Quy tắc bảo trì hiện hành — 09/12/2026

- Web Production duy nhất: web/vercel-office. Primary Worker: backend/cloudflare. Second: backend/ai-cloud. Desktop: desktop. Authoring và pinned runtime là hai ranh giới build khác nhau.
- decision_engine.py điều phối lựa chọn. modal_decision.py và atlas_cloud.py giữ giao thức riêng. decision_lifecycle.py dùng chung vòng đời giữ lượt/gọi một lần/kết thúc ledger của Jev và Modal; Clef giữ ledger Second.
- Không đổi fingerprint, model, endpoint, chính sách chi phí, secret, schema D1, asset manifest hoặc release pin trong refactor thuần.
- Inventory tại 7fb5599: 500 blobs, 34,836,716 bytes; 156 public assets; CSS 557,931 bytes; app.mjs 664,766 bytes. Có 4 nhóm trùng hash giữa runtime/authoring/recovery. Giữ cho đến khi kiểm tra phụ thuộc.
- PR #12 diverged (4 commit chỉ trên head, 60 commit chỉ trên main ở baseline audit): không merge/đóng vội. #28 CSS và #32 engines cần port theo main; giữ nguyên lịch sử.
- Trước mỗi PR: đọc TASK_BOARD, kiểm tra SHA đang phục vụ, thay đổi nhỏ, test hành vi và checksum, không commit khóa. Sau merge: verify alias, log và smoke có quyền; giữ rollback.
- Các số liệu bên dưới là lịch sử; roadmap hiện hành ở TASK_BOARD.md.

# Maintenance and performance — 2026-12-04

Canonical release root: web/vercel-office. Baseline Production 5fe2b76c70367178f479dbc748d22d516f17a53f (dpl_G9FQYDxueYoxFdQicESsxBCd4iK2). Keep API paths, login, project storage key, Desktop pin, and packed 3D assets stable.

## Source map

| Area | Entry point | Responsibility |
| --- | --- | --- |
| Web shell | public/index.html | Navigation and accessible DOM |
| Lazy 3D | public/office-bootstrap.mjs | Load once only for office view; replay handoff |
| Frame policy | public/runtime-performance.mjs | 60/30 update cap, suspend hidden/dashboard/offscreen loop, low device policy |
| Pinned 3D bundle | public/app.mjs | Current deployed renderer, camera fitting, Galaxy Craft; do not rebuild in place from historical authoring |
| Authoring | web/studio-natural, web/studio-compact | Editable Three.js behavior and asset loading |
| Editor | public/editor.mjs, editor-storage.mjs | Project state, bounded write batching, UI rendering and API calls |
| Presentation | public/studio-ui.mjs, glassy-ui.mjs | Coalesced preview and dashboard updates |
| Cloud / API | api/cloud.py, public/cloud-google.mjs | Authenticated data, existing OAuth unchanged |
| AI / desktop | services/, backend/, desktop/ | Existing separate layers, unchanged runtime |
| Download | desktop-release.json, downloads.py | Explicit approved installer |
| Build | build_ui.py, asset-manifest.json, vercel.json | Offline validation, reviewed asset cache headers |
| Tests | tests/, desktop/test_performance_browser.mjs | Safety and deterministic performance fixtures |

Current production app.mjs contains historical presentation and camera patches absent in authoring app.mjs. Do not blindly bundle and overwrite. Source-level frame/natural-layer changes mirrored in the exact existing production bundle using unique checked anchors; full authoring-to-runtime parity remains a separate migration. npm run build:3d now stages authoring output under build/authoring. Keep previous sources and Git history. Do not automatically deduplicate CSS selectors with unknown cascade effects.

## Changes and measurements

- Direct writing/dashboard navigation no longer fetches the ~664 KB uncompressed 3D JS bundle or begins the 3D model requests. Normal office still progressively loads the room and 12 characters.
- Frame gate caps simulation and renders together. At synthetic 120Hz, 121 callbacks become 61 updates in normal mode or 31 in economy mode, including initial tick; no claim about physical FPS. Clock reset prevents elapsed time jump. Intersection/visibility/view changes stop the GPU animation loop.
- Head/neck rotation reuses a parent quaternion and agent world frame per apply; no per-axis clone, same pose math. Keep rig tests.
- Local editor batches writes at most once per 180ms burst, flushes on focusout/pagehide/hidden and explicit actions; preserves the storage key/schema. No repeated full project-list rebuild on input; Markdown preview updates only when visible/read mode. Dashboard stats update on persisted state and opening.
- Cache hashed texture filenames for one year, named model assets for one hour with revalidation. No auth/API caching change. File sizes/asset integrity pinned.
- No measured 1000x speedup. Browser fixture validates lazy-loading and persistence using a stub renderer, not a physical GPU benchmark. Full real GPU profiling, shader compile/texture VRAM budgets, compressed GPU textures and CSS cascade consolidation require dedicated device-level tests.

## Safe release

Run npm ci && npm test, Python safety suite, offline manifest verification, browser fixtures, then Preview and production verification. Check that 3D asset paths and existing API behavior are unchanged. Maintain a rollback commit; do not delete model source or rebuild Windows for web-only optimization.

## Follow-up safeguards

No new character fetch or scene integration starts while writing/dashboard/background is active; an already in-flight request may finish. Economy mode also disables live backdrop blur on the 3D overlay. Build checks the complete public inventory and requires each immutable texture filename to match SHA256 of its actual bytes. Real WebGL smoke on headless software Edge checks 12 agents, finite rig transforms, zero new renders while writing, and resume. It reports timings but does not establish a speedup on physical hardware.
