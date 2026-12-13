# Integration release · 13 December 2026

Current integration scope, requirement statuses, validation and release receipts are tracked in [Final integration checkpoint](FINAL_INTEGRATION_20261213.md). Earlier entries below are historical and do not supersede that scoped matrix.

---

# P1-B offline Statistics pilot · 2026-12-13

Live Production offline canary: checkpoint 1/1, mean 4, one background claim, zero model calls. Exact CI and rollback IDs are in [P1-B background acceptance](P1B_BACKGROUND_ACCEPTANCE.md). Isolated workerd validation is separate from live multi-device acceptance.

---

# Native Search Harness · 2026-12-11

Production `a0021c7` (PR #82) is READY. Sofia Native Search → Mia completed 2/2 actual nodes and survived reload. Search used zero model tokens; Mia returned HTTP 200 with 1,200 tokens total. Current coverage is one imported public snapshot; no query-time crawl. Human citation-format review remains required because the draft used the full source ID rather than the excerpt ID. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md) for CI, source/packet/request evidence and rollback. Runtime mesh animation remains pending; older local-only notes below are historical.

---

# P1 Unified Harness · 2026-12-10

236 Python tests, 116 backend/UI tests and 14 npm tests passed; real disposable Cloudflare D1 passed 15 checks. Final safety, WebKit and source CI passed. Production completed the real 8-step Harness workflow and restored it after reload. New runtime claim/permission/recovery tests use actual SQL. Controlled model/browser fixtures are explicitly distinguished from live production inference. See [P1 Harness acceptance](P1_HARNESS_ACCEPTANCE.md) for final release evidence.

---

## Unified Harness H0 regression contract

The original #67 head failed stale HTTP, bundle and WebKit checks. The candidate asserts HTTP 400 before reservation or fallback and no legacy button; Local and guarded alternatives remain. These tests never call a model or Modal GPU. See [Unified Agent Harness](UNIFIED_AGENT_HARNESS.md).

# P1.1 v2 — đã phát hành, nghiệm thu lõi thành công

Production `0e23e2b` đã READY. Đã xác minh Google login; Local/Clef phân loại và chọn nhân sự; liên kết quyết định → Emma/Cohere; bản nháp và lịch sử sau reload; cổng duyệt buộc xác nhận rồi Áp dụng. Mẫu dịch sau PR #66 đã trả tiếng Anh. Phân tích sâu Atlas bị provider Gemini trả HTTP 503 (`provider_unavailable`), kết thúc review và không tự gửi lại; chưa chứng nhận thành công engine này. Jev trả phí và Modal GPU chưa kích hoạt. Bản nháp vẫn cần duyệt chất lượng.

108 mẫu Clef native và 26 kiểm tra D1 biệt lập là các bộ bằng chứng riêng, không thay thế nghiệm thu ứng dụng. Chi tiết: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md), [P11_AUTHENTICATED_ACCEPTANCE.json](P11_AUTHENTICATED_ACCEPTANCE.json), [P11_RELEASE_CHECKPOINT.json](P11_RELEASE_CHECKPOINT.json).

Bằng chứng v1 được giữ tại [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); checkpoint v2 ở trên là trạng thái hiện hành.

# Bằng chứng hiện hành — 09/12/2026

| Thay đổi | Bằng chứng | Giới hạn |
|---|---|---|
| PR #35 | [Worker CI 48092948032](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48092948032), [Safety 48092948106](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48092948106) SUCCESS | Quota fixture/SQLite; chưa inference thật |
| PR #36 | [Safety 48217768424](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48217768424) SUCCESS cả 4 jobs, Preview READY | Modal contract, consent, UI fixture, không chạy GPU |
| PR #37 | [Safety 48220162071](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48220162071) SUCCESS cả 4 jobs, merged 01faf98 | OAuth fixture, không xác nhận user session |
| PR #38 | [Safety 48220776304](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48220776304) 4 jobs thành công; Preview READY; Production 3ff1869 | Không chạy AI, giữ cấu hình |
| PR #39 | [Safety 48222275422](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48222275422), [WebKit 48222275469](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48222275469) thành công; Preview READY, 165 Python / 18 UI / 156 asset pins; Production 1b7eed4 | Phiên Cloud thật có sẵn giữ qua tải lại; gợi ý nội bộ Atlas/Mia/Emma trên Agent với điều phối tắt. Không xác nhận đăng nhập mới, Clef inference hoặc Modal GPU |

Xem [PROJECT_STATUS.md](PROJECT_STATUS.md) cho SHA và rollback đã xác minh. Tài liệu cũ ở dưới chỉ để tra cứu lịch sử.

# Checkpoint đã merge · 04/12/2026

- PR #4 merged theo yêu cầu người dùng tại ea6fa1d. [Safety CI main 47316820301](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47316820301): SUCCESS.
- Mã ứng dụng4e82c3e: [push 47315132198](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47315132198) và [PR 47315140981](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47315140981) SUCCESS. 166 Python, 24 Node tests; 20 evidence/retrieval assertions; 151 public assets.
- Candidate be189d22…/663580B đã qua Windows WebGL, hồng/navy desktop-mobile ngày/đêm, 12 agents/rig/pause-resume và 2 camera tests. Public bundle không đổi. Chưa so sánh pixel toàn bộ hoặc nghiệm thu GPU vật lý.
- Production sau merge dpl_5L7k541N6JkpyQaNziwCpo18EpBh READY. Root và Download HTTP 200; AI HTTP 200 enabled=false/freeOnly=true; Cloud health HTTP 200 configured=true/version0.22.0-google-owner. Không suy ra đã đăng nhập hoặc gọi AI thật từ health.
- Đã xóa nhánh PR, dọn 5 worktree cùng build/package/probe/log QA; workspace main sạch trước các chỉnh sửa tài liệu. Không đụng tệp upload, rollback, bộ cài, Preview hay dữ liệu người dùng.
- Báo cáo bên dưới ghi quá trình trước merge. Đọc checkpoint đầu trang trước để không chạy lại các kiểm thử đã có bằng chứng. Cập nhật chỉ ở tài liệu sau merge không thay mã ứng dụng đã kiểm thử.

# Cầu nối một Agent và cấu hình Free Only

- 13 integration test mới đạt trên mã ghép: consent đúng SHA, adapter/gateway thật qua HTTP giả, checkpoint/restart, lease/concurrency/idempotency, kết quả chưa rõ không replay, citation IDs lạ bị giữ, kiểm tra phiên và duyệt/reject theo SHA. Không gọi provider thật.
- Account 24/live 17/HTTP 13 tests đạt sau sửa duyệt hết hạn/thu hồi khóa trước primary và fallback. Tổng bộ Python tăng từ 149 lên 166; CI head mới sẽ là nguồn nghiệm thu đầy đủ.
- Mẫu 3 provider được kiểm tra ở trạng thái tắt, khóa/owner trống, chưa phê duyệt miễn phí. Không đổi cấu hình Cloud/Google.

# Nghiệm thu D1 biệt lập · tiếp tục từ b5a929b

- Safety push 47311249579 SUCCESS đúng b5a929b; PR #4 Draft, mergeable. Không chạy lại test đã xanh.
- Preview dpl_7psZ7kAFy4mMKN8sJc6zV6wAVtcw vẫn READY đúng b5a929b. /api/ai-live HTTP 200 enabled=false; /api/cloud HTTP 503 configured=false nên READY chưa phải nghiệm thu Cloud.
- **27 remote D1 checks PASS**: migration chạy lại giữ project cũ, quick_check/foreign keys, hai session tổng hợp/expired/logout/owner forgery, stale revision, concurrent owner/global quota, idempotency/lease/no refund, pairing/revoke/cascade. Chạy actual module code bằng D1 API adapter; không dùng deployed Worker HTTP hoặc Google OAuth. [Chi tiết và SHA nguồn](d1-acceptance-20261204.json).
- D1 riêng với replication disabled đã xóa và xác minh vắng mặt. D1/Worker đang phục vụ không đổi. Không gọi provider.
- Lặp lại: tạo D1 trống đúng tên trong script, chạy python scripts/build_d1_acceptance_probe.py NEW_UUID, thực thi output qua Cloudflare connector cùng account; thu report rồi xóa D1 riêng. Script từ chối UUID D1 đang phục vụ và database khác tên/không trống.
- Source camera/alpha/ngày-đêm/scheduler đã port từ pinned runtime; 2 kiểm thử camera đạt. Candidate be189d22… dựng hai lần trong RAM giống bytes. Strict byte parity vẫn FAIL có chủ đích; job Windows candidate mới là bước kiểm tra render, chưa thay public. Tổng Node24 test; xem SOURCE_PARITY.md.

# Checkpoint V1.0 · 04/12/2026

Theo dõi SHA, GitHub Actions và deployment trên [PR #4](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/4). Các báo cáo cũ ở dưới dành cho việc đối chiếu.

- Baseline 97d30d9: deterministic, Node regression, Download browser và Performance browser đạt. [Safety CI](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47308511889) lỗi màu WebGL cũ; [Source recovery](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47308511724) đạt.
- Commit 17ded8f: [Windows Edge CI](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47310716402) đã đi qua WebGL, palette, hình học 12 nhân vật, dừng render và tiếp tục, rồi phát hiện test giọt nước đòi độ nâng cũ. Test giọt nước tiếp theo đo theo tâm ở 20px desktop / 12px mobile, vẫn yêu cầu 1080ms, dừng ở đỉnh và trở lại trục.
- Kiểm tra cục bộ: 149 Python test, 22 Node test và 20 assertion evidence/retrieval. SQLite chạy lại hai migration, giữ dữ liệu project và không có lỗi integrity/foreign key. Build offline pin 151 tài nguyên. QA AI và export dùng dữ liệu thử, không gọi provider.
- WebGL chạy bằng renderer phần mềm Edge, có 12 nhân vật và không tăng frame khi bàn biên tập mở. Chưa đo INP/LCP/CLS trên thiết bị thật.

# Kết quả kiểm thử — 04/12/2026

Nhánh `work/v1-readiness-20261204`, base `f7f88cfe74d667f0944e60b59016514c7320ee63`. Commit checkpoint và CI được liên kết trong draft PR; không dùng base SHA làm SHA của mã mới.

| Nhóm | Kết quả local | Phạm vi |
| --- | --- | --- |
| Local engine | PASS 39 tests | Files/CSV/PDF/Office, queue, workflow prep, 6 tests xuất notes |
| Source package | PASS 3 tests | Private/untracked exclusion, symlink, latest source inventory |
| Foundation router | PASS 8 tests | FreeOnly, circuit, paid model reject, uncertain replay |
| Web account/device/live/routes | PASS 46 tests | 12 HTTP/patch, 11 account, 6 device, 17 live/transport fixtures |
| Graph/preview | PASS 4 tests | Local fixture graph; legacy live path disabled |
| Cloud bridge | PASS 3 tests | Fake upstream, headers/no redirects/error sanitation |
| SQLite schema | PASS script | Owner predicates, stale revision, cascade |
| Python dependency consistency | PASS pip check | Installed fresh environment; not dependency security certification |
| 3D/replay | PASS 9 Node tests | Behavior bounds, ordering; not visual equivalence |
| Cloudflare OIDC/quota/device | PASS 9 Node tests | Local signature/SQL fixtures; not deployed auth |
| Evidence review/folder retrieval | PASS 8 + 12 assertions | Existing local JS checks |
| Pinned public assets | PASS 126 checks | Historical public manifest; not latest full parity |
| Offline build/package | PASS | Canonical build uses committed files; SHA256 package manifest |
| Source inventory parity | FAIL release gate | Report strict audit below; differences include intentional new fixes |

Python total: 103 tests. Node total: 18 tests plus 20 assertions. An initial schema command used a nonexistent Node filename; corrected to `python backend/cloudflare/test_schema.py`, which passed.

Commands are the steps in `.github/workflows/local-engine.yml`, plus `node desktop/test_research.mjs`, `python scripts/audit_production_source.py --baseline docs/hybrid/baseline-audit-20261204.json --strict`, and `python web/vercel-office/build_ui.py`. Strict parity intentionally exits nonzero while any inventory entries differ/missing.

Production read-only: `/`, `/hybrid.html`, `/api/ai-live`, `/api/cloud` HTTP 200. AI enabled=false. No provider inference, authenticated account action or remote migration performed. Configured health is not login proof.

Windows: workflow [47152593262](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47152593262) succeeded at base f7f88cf. Windows Edge synthetic folder/PDF/DOCX/XLSX/revoke checks and 2 Rust tests passed. NSIS x64 artifact 15751540568 expires 2026-12-17; ZIP digest `135dc40ff378e691aa1eaa939916b0115bec5b6a7983e07028fb4e1cdd596fed`. This digest is not the installer EXE checksum. No clean install/uninstall or signing evidence.

3D source esbuild succeeds but differs from preserved Production app.mjs; generated candidate was kept outside source and not substituted. Browser rendering/performance, live AI end-to-end, remote recovery, quota exhaustion at provider, PDF export and clean Windows installation remain unverified.

## Remote checks for checkpoint 3cfe1d2

- Source recovery push run [47253263371](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253263371): PASS.
- Safety push run [47253263416](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253263416): regression PASS; deterministic FAIL because the new graph test step lacked langgraph-checkpoint-sqlite. Corrected CI to install the existing services/ai/requirements.txt as well. This was a CI environment issue, not a passed run.
- Vercel Preview creation did not execute: target=preview was rejected by the API; retry without explicit target was rejected by automatic approval review as potentially Production. No new deployment or project configuration change resulted.

## Verified correction — code commit 2b30052d97844aff9e588c038acd0e04db7078c8

- [Safety push 47253611485](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253611485): SUCCESS.
- [Safety PR 47253617611](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253617611): SUCCESS; deterministic and regression jobs both passed.
- [Source recovery 47253617653](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253617653): SUCCESS.
- Fresh separate checkout of 2b30052: canonical build, 126 pinned asset checks, 167-file Git-only source package and standalone package build all passed.
- Latest inventory comparison: 17 identical source entries, 4 missing historical entries, 7 different (including deliberate security/build changes), 0 unverifiable hashes. Missing: build_pinned_nav.py, hydrate_assets.py, public/galaxy-nav-fix.css, test_hybrid.mjs. This is still a release blocker, not a failed development build.
- Production rechecked after work: dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs remains READY on both existing domains.
- A separately observed READY preview dpl_2dALFESzgLLJ9vh6fTRHYmR7RU1Q has no Git SHA metadata; it was not created by this checkpoint and is not validation of this PR.
- Official API docs state omitted target defaults to preview (https://vercel.com/docs/rest-api/deployments/create-a-new-deployment#body-target). After consulting that evidence, automatic approval review still rejected the request because it requires an explicit non-Production target. No further deployment attempt was made. Preview creation remains blocked pending approval or an independently verified explicit non-Production environment. No Production promotion/configuration change was performed.

Draft PR: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/2. These closing documentation edits do not modify the tested application code.

Native Search: `python -m unittest discover -s tests/local_engine -p 'test_native_search*.py' -v` verifies exclusivity, explicit retry, timeout classification, storage, read-only tools and consent fixtures. The **Native Search live smoke** artifact records a separate external DNS/TLS/index result on a bounded public seed. Fixture results never substitute for live evidence.

## P1-A checkpoint

P1-A local regression: 21 Harness/SQLite integration tests and 20 Worker/state/citation tests. These do not substitute for CI, real D1 or live Production receipts. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).

### Harness performance checks
Paired local fixtures for the 2-slot scheduler, frontend boot/polling, D1 reads and warm deterministic statistics, including result parity and exact approval safeguards. See [PERFORMANCE_BENCHMARK.md](PERFORMANCE_BENCHMARK.md) for measurements and scope.
