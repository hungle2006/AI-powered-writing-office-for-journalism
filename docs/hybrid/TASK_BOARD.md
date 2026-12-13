# Integration release · 13 December 2026

Current integration scope, requirement statuses, validation and release receipts are tracked in [Final integration checkpoint](FINAL_INTEGRATION_20261213.md). Earlier entries below are historical and do not supersede that scoped matrix.

---

# P1-B offline Statistics pilot · 2026-12-13

Offline Statistics: live tab-closed canary verified. Remaining P1-B: live cross-device controls and interruption recovery, dependency continuation, delayed jobs, heartbeat and separately approved provider calls. See [P1-B background acceptance](P1B_BACKGROUND_ACCEPTANCE.md).

---

# Native Search Harness · 2026-12-11

Production `a0021c7` (PR #82) is READY. Sofia Native Search → Mia completed 2/2 actual nodes and survived reload. Search used zero model tokens; Mia returned HTTP 200 with 1,200 tokens total. Current coverage is one imported public snapshot; no query-time crawl. Human citation-format review remains required because the draft used the full source ID rather than the excerpt ID. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md) for CI, source/packet/request evidence and rollback. Runtime mesh animation remains pending; older local-only notes below are historical.

---

# P1 Unified Harness · 2026-12-10

Implemented durable DAG claims, bounded parallel batches, exact context approval, scoped memory CRUD, seven tool adapters, legacy AI gateway reuse and persisted office state. Release verification and remaining Native Search / mesh animation / Windows acceptance are tracked in [P1 Harness acceptance](P1_HARNESS_ACCEPTANCE.md); do not mark all P1 complete.

---

## Scientific Runtime — P0–P7 candidate (09/12/2026)

PR [#69](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/69) extends the existing project; see [scientific runtime implementation and acceptance](SCIENTIFIC_RUNTIME_P0.md). Algorithm-first, no new AI provider or Windows install. P1–P6 implemented incrementally with bounded scopes; P7 pending exact latest CI and live authenticated acceptance. Remaining: autonomous model-selected tool loop, large/scanned PDFs, persistent semantic/vector retrieval, journal-specific templates and semantic review quality; do not label as fully finished. Production flag remains off.

## Unified Harness H0

Complete PR #67 and verify retirement before opening a runtime flag. Then reuse the Sofia queue and approved evidence preview for the first H1 acceptance. See [Unified Agent Harness](UNIFIED_AGENT_HARNESS.md).

# P1.1 v2 — đã phát hành, nghiệm thu lõi thành công

Production `0e23e2b` đã READY. Đã xác minh Google login; Local/Clef phân loại và chọn nhân sự; liên kết quyết định → Emma/Cohere; bản nháp và lịch sử sau reload; cổng duyệt buộc xác nhận rồi Áp dụng. Mẫu dịch sau PR #66 đã trả tiếng Anh. Phân tích sâu Atlas bị provider Gemini trả HTTP 503 (`provider_unavailable`), kết thúc review và không tự gửi lại; chưa chứng nhận thành công engine này. Jev trả phí và Modal GPU chưa kích hoạt. Bản nháp vẫn cần duyệt chất lượng.

108 mẫu Clef native và 26 kiểm tra D1 biệt lập là các bộ bằng chứng riêng, không thay thế nghiệm thu ứng dụng. Chi tiết: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md), [P11_AUTHENTICATED_ACCEPTANCE.json](P11_AUTHENTICATED_ACCEPTANCE.json), [P11_RELEASE_CHECKPOINT.json](P11_RELEASE_CHECKPOINT.json).

Bằng chứng v1 được giữ tại [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); checkpoint v2 ở trên là trạng thái hiện hành.

# Bảng việc hiện hành — 09/12/2026

**Theo dõi P1 Dual Intelligence theo Master Prompt tại [P1_ACCEPTANCE.md](P1_ACCEPTANCE.md).** Bảng P1 cũ bên dưới dùng mã lịch sử, không phải bảy mục trong Master Prompt.

Xem [PROJECT_STATUS.md](PROJECT_STATUS.md) để biết checkpoint, [TEST_REPORT.md](TEST_REPORT.md) để biết giới hạn bằng chứng. Trạng thái chỉ cập nhật khi có SHA và chứng cứ mới. Không gọi một tính năng hoàn thành chỉ vì có adapter hoặc fixture.

| Ưu tiên | Hạng mục | Hiện trạng | Điều kiện hoàn thành |
|---|---|---|---|
| P0.1 | OAuth Cloud | PR #37/#39 đã phát hành; phiên có sẵn giữ sau tải lại | Nghiệm thu đăng nhập mới, thu hồi phiên, và nút bắt đầu trên deployment URL bảo vệ |
| P0.2 | Một Agent thật | Adapter/vault/workflow có sẵn | Mẫu Việt, provider đã duyệt, usage thật, bản nháp bền vững, kiểm tra lỗi 429/503/token_limit |
| P0.3 | Clef Second | Cấu hình Free bật; gợi ý nội bộ không cần điều phối đã chạy thật | Xác minh gói/hạn mức, chạy một quyết định thử có đồng ý và đối chiếu ledger; quyền hết hạn 15/12/2026 22:00 (VN) |
| P0.4 | Jeeves Modal | Adapter đã merge, GPU tắt | Kiểm tra credit/giới hạn tiền, volume, L4, idle timeout, phê duyệt chi phí, 1 inference có phép |
| P0.5 | Refactor an toàn | PR #38 đã phát hành sau CI và Preview | Các đợt tách tiếp theo cần nghiệm thu riêng; giữ fingerprint, quyền, quota và endpoint |
| P1.1 | Multi-Agent | Quy trình tuần tự có duyệt | Một luồng thật đầu-cuối; mở rộng 12 Agent theo bằng chứng, retry có chủ đích, không replay tự động |
| P1.2 | Adaptive Token Engine | Prompt/dedupe nền tảng | Baseline token/độ đầy đủ, context selector, ngân sách từng role, không cắt evidence quan trọng |
| P1.3 | Evidence/Quality/Memory | PR #32 cũ, chưa merge | Port lên INTELLIGENCE, schema cô lập, Choice/Score/Noul, BGE-M3, quyền lưu/xóa/retention; đánh giá Việt |
| P1.4 | Research Engine | Local retrieval/evidence nền tảng | Nguồn thật, DOI/link, đối chiếu mâu thuẫn, trích dẫn đúng; không bịa nguồn |
| P2.1 | Frontend CSS | PR #28 cũ | Rebase từng nhóm selector, test viewport desktop/mobile, palette ngày/đêm, nav giọt nước |
| P2.2 | 3D source parity | Runtime pin, authoring khác bytes | Visual parity, lazy load, kiểm tra 12 nhân vật, đo INP/LCP/CLS và FPS thiết bị thật |
| P2.3 | Gateway modularity | api/cloud.py còn nhiều nhiệm vụ | Tách OAuth/transport/dispatch sau login acceptance, giữ HMAC/OIDC/cookie/origin |
| P2.4 | Desktop | Windows 0.30.1 pin | Cài/gỡ máy sạch, ký, đồng bộ, thu hồi quyền; một installer duy nhất |
| P2.5 | Repo/PR hygiene | PR #12 cũ có 4 commit riêng; #28/#32 còn nội dung | So sánh/cherry-pick hoặc ghi rõ superseded trước đóng; giữ lịch sử và rollback |
| P3.1 | Security + E2E | Fixture đã có | Owner isolation môi trường biệt lập, hết hạn, quota, recovery, export PDF/DOCX, web/desktop sync |
| P3.2 | V1.0 Official | Chưa đủ nghiệm thu | Tất cả gate trên, release notes, rollback test và bằng chứng live |

**Các checkpoint lịch sử bên dưới không ghi đè bảng hiện hành.**

# Bảng công việc V1.0 · 04/12/2026

[PR #4](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/4) đã merge theo yêu cầu người dùng, checkpoint ứng dụng `ea6fa1d33b7b8c61f555ed3c5c2565a133273b28`. [Safety CI trên main](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47316820301) thành công. Production được xác minh READY tại checkpoint này, deployment `dpl_5L7k541N6JkpyQaNziwCpo18EpBh`; web/Download/AI/Cloud health HTTP 200. AI vẫn tắt. Baseline `97d30d9` và deployment `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg` được giữ làm rollback. Đây chưa phải nghiệm thu V1.0 Official. Các cập nhật dọn tài liệu sau checkpoint không thay mã ứng dụng.

```mermaid
flowchart TD
    P0["P0 Ổn định nguồn và CI"] --> P1["P1 Kết nối AI miễn phí"]
    P0 --> P3["P3 Cloud và phân quyền"]
    P3 --> P4["P4 Desktop và thiết bị"]
    P3 --> P1
    P1 --> P2["P2 Điều phối Agent"]
    P4 --> P5["P5 Bằng chứng và biên tập"]
    P2 --> P5
    P2 --> P6["P6 Trạng thái thật trên 3D"]
    P0 --> P7["P7 Hiệu năng và giao diện"]
    P3 --> P8["P8 Kiểm tra bảo mật"]
    P5 --> P9["P9 Nghiệm thu xuyên suốt"]
    P6 --> P9
    P7 --> P9
    P8 --> P9
```

| ID | Phụ thuộc | Trạng thái và bằng chứng | Tệp chính | Tiêu chí nghiệm thu còn lại |
| --- | --- | --- | --- | --- |
| P0.1 | — | Đạt tại b5a929b: Safety push 47311249579 và PR 47311258927 thành công, gồm WebGL, hồng/navy ngày/đêm desktop/mobile, 12 nhân vật, pause/resume và giọt nước 1080ms. Main và Production khớp SHA; 151 tài nguyên qua checksum | `desktop/test_real_3d_browser.mjs`, `.github/workflows/local-engine.yml` | Đã merge; giữ bằng chứng 4e82c3e và main ea6fa1d. Thay đổi mã tiếp theo cần CI mới |
| P0.2 | P0.1 | Đã port camera, alpha, ngày/đêm và scheduler sang authoring. Candidate `be189d22…` dựng lặp lại ổn định; 2 kiểm thử camera khớp helper đã pin; public bundle `8b184f23…` giữ nguyên | `web/studio-natural`, `web/vercel-office/public/app.mjs` | CI candidate riêng đã đạt tại 4e82c3e; còn review hình ảnh trước khi thay bundle. Bytes vẫn khác; xem SOURCE_PARITY.md |
| P1.1 | P0, P3 | Production `/api/ai-live` trả HTTP 200, `enabled:false`, `freeOnly:true`. Không có biến `OFFICE_AI_*` trong danh mục Vercel đã đọc. Adapter Gemini/Groq/OpenRouter có sẵn. PR thêm chẩn đoán cấu hình Free Only, sổ quota và quota còn lại | `web/vercel-office/live_ai.py`, `account_ai.py` | Tài khoản/model miễn phí được duyệt, cấu hình kín và chạy một Agent thật |
| P2.1 | P1, P3 | DAG cục bộ có checkpoint/lease/idempotency, phần chuẩn bị chạy trong kiểm thử. Default claim Agent bên ngoài vẫn khóa; thư viện một Agent có consent/checkpoint/review và 13 integration test | `services/local_engine`, `services/ai` | Gắn thư viện vào dịch vụ/API/UI; nghiệm thu provider thật và đồng bộ. Yêu cầu chưa rõ kết quả giữ để kiểm tra, không tự replay |
| P3.1 | P0 | Gateway Google hiện có. Cả hai migration qua SQLite cục bộ, gồm chạy lại và giữ project cũ. D1 đang phục vụ chưa có bảng ledger và thiết bị; D1 riêng đạt 27 kiểm tra rồi đã xóa | `api/cloud.py`, `backend/cloudflare` | Worker biệt lập tương thích và kiểm thử OAuth/public HTTP với hai tài khoản thật; probe D1 chỉ dùng phiên giả lập |
| P4.1 | P3 | Bộ cài thử Windows x64 0.30.1 có Release, SHA256. Bộ đọc thư mục File API có PDF/DOCX/XLSX và văn bản | `desktop`, `desktop-release.json` | Cài/gỡ Windows sạch, native NTFS, thu hồi và đồng bộ có phép |
| P5.1 | P2, P4 | Evidence Pack có truy vết SHA và duyệt, xuất DOCX/Markdown/LaTeX/BibTeX và thêm HTML/CSV cục bộ trong PR | `services/local_engine` | Tìm nguồn trực tuyến thật, liên kết quy trình báo chí/khoa học/thí nghiệm và xuất PDF |
| P6.1 | P2 | Bộ kiểm thử kiểm tra 12 nhân vật, rig hữu hạn và render dừng/tiếp tục | `public/office-bootstrap.mjs`, `public/app.mjs` | Dùng sự kiện tác vụ thật cho trạng thái, thông tin nhân sự và chỉ số |
| P7.1 | P0 | Lazy load 3D, worker giải nén và truy vấn dữ liệu, giữ thời gian dừng của giọt nước | `public/runtime-performance.mjs`, `desktop/test_performance_browser.mjs` | Profiling trên thiết bị thật, p75 INP/LCP/CLS và nghiệm thu cảm ứng |
| P8.1 | P1, P3, P4 | Có kiểm thử phòng thủ cho phiên, origin, quota, đường dẫn cục bộ và replay | `backend/cloudflare/*test*`, `web/vercel-office/test_*.py` | Đo và kiểm chứng cách ly hai tài khoản và thao tác có duyệt trên môi trường biệt lập |
| P9.1 | P1–P8 | Chưa đạt. 166 Python test gồm 13 integration một Agent, 4 ca duyệt provider bổ sung cùng các kiểm thử trước, 24 Node test, 20 assertion evidence/retrieval | `.github/workflows`, `docs/hybrid/QA_CHECKLIST.md` | Đăng nhập → Evidence Pack → Agent thật → bản thảo → duyệt → xuất → đồng bộ → thu hồi |

## Candidate PR #5 — Agent Memory

- Unified account gateway, task persistence, human review and three-stage local DAG are in PR #5, not Production. Memory library adds explicit retention, owner/project/role scopes and consent-bound memory selection. Await exact commit CI.
- Remaining: isolated Cloudflare Worker/D1 and OAuth, live free provider, Web/Desktop integration, project membership, deletion/retention policy across stored drafts and backups, twelve-agent orchestration.

Rollback mỗi thay đổi trong PR bằng cách revert commit tương ứng. Bản rollback Vercel đang phục vụ là `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg`. Migration đã chạy trên SQLite tạm và D1 disposable riêng, không áp lên D1 đang phục vụ. Xem d1-acceptance-20261204.json và RELEASE_CHECKLIST.md.

## RC3.4 — Multi-Agent candidate (06/12/2026)

- Production baseline RC3.3 `26cf0cc` / Worker v19; user supplied successful real Gemini test and task (HTTP 200, stop; 3.15s / 9.80s). Not evidence of streaming UI or other providers.
- Candidate adds twelve specialized instructions, owner-bound immutable sequential plans and role-specific vault revisions, stable step IDs, explicit consent and saved drafts, bounded excerpts with truncation marker and relevant draft plus critique for editing, 5-role preset / optional all twelve, browser-driven sequential execution and pause. No hidden background job, no automatic retry, no paid fallback.
- New additive `migration-ai-workflows.sql`; both Worker and Vercel require `OFFICE_AI_WORKFLOW_ENABLED=1` after isolated validation and production authorization. Existing quota 12 requests/account/24h still applies. Plans are deterministic order chosen by user, not dynamically generated by Atlas; research roles have no live retrieval, no parallel DAG or full-context final synthesis across all drafts. Human review remains required.

## P0 AI Core Completion — 06/12/2026

Baseline: GitHub `main` and Vercel Production both `8fa3f286544bae4248eff1360f7acfd363ba0efc` at audit time. Production deployment `dpl_5jYL23exu1q8Pfs9R8KnL55uB4TT` READY; keep as rollback. Baseline push source recovery, Safety CI and WebKit succeeded. The legacy public `/api/ai-live` operator route is intentionally disabled; this does **not** prove that owner-scoped Agent inference is disabled. Cloud public health is configured and the vault flag is on; neither proves live OAuth, a usable key, or quota. No secrets inspected.

| Phase | State | Evidence or remaining exit condition |
|---|---|---|
| P0.0 Audit | DONE for this checkpoint | Compared deployed source, gateway, account adapter, workflow candidate, Worker and local engine; reused the four commits from PR #12 rather than replacing its orchestrator. |
| P0.1 Provider engine | PARTIAL / live BLOCKED | Existing Gemini SSE, Groq and OpenRouter adapters, quota and approved 429 fallback retained. Now reject ambiguous choice responses and non-persistable text; classify interrupted HTTP reads without fallback. Need an authorized test account, approved free model and isolated real runs. |
| P0.2 12 Agent roles | PARTIAL | Preserves the existing 12 character IDs and routing; dedicated instructions are checked and wired to the providers. Independent live acceptance, evidence validation, scope isolation and export are not implied by the role prompts. |
| P0.3 Multi-Agent | PARTIAL | Rebased PR #12 on the mobile release; durable sequential plan and fenced lease/reservation behavior in fixtures. Each step now requires review of exact input; no hidden background calls, automatic replay, parallel DAG, or live rollout. |
| P0.4 Memory | PARTIAL | Local scopes/retention and selected context exist in `services/local_engine/memory.py`; no new cloud retrieval or storage wired in this candidate. |
| P0.5 Evidence & research | PARTIAL | Existing local document and evidence pipeline and consented Crossref/PubMed lookup kept; workflow remains planning/drafting only, not independent verification or automatic web research. |
| P0.6 Real status | PARTIAL | Existing Agent task overview and saved stage states reused. No new 3D status source or unverified progress display. |
| P0.7 Command Center | PARTIAL | Saved plans and exact request preview, next-step approval and draft inspection; no background scheduler or durable cancellation of an in-flight provider call. |
| P0.8 Human review | PARTIAL | Preview performs no inference or reservation. Execution compares SHA-256 of exact step, provider route and payload before dispatch. A changed draft or route requires a new preview. Existing review and editor handoff remain; no auto-publication. |
| P0.9 Security | PARTIAL | No changes to OAuth, cookie, deployed secrets or Production D1. Existing owner binding and atomic reservations preserved; real dual-account acceptance and isolated migration required. |
| P0.10 Performance | PARTIAL | Preview and dispatch are user-triggered; no new background polls; mobile nav and lazy WebGL preserved. Physical device measurements not collected. |
| P0.11 Acceptance | PARTIAL | Local Python, Worker/UI fixtures and offline asset check only; see PR checks for exact candidate. Fixtures do not certify external API or real account isolation. |
| P0.12 Deployment | PARTIAL | Draft PR and Preview only; do not release while live acceptance, isolated Worker/D1 migration and feature gate verification are unmet. |

### First live acceptance gate

Use an isolated Preview with a compatible Worker and separate D1/OAuth configuration. Start with one authorized Google test account and one verified free Gemini model in the existing encrypted role vault; have a second authorized account for isolation. Keep credentials out of chat and repo. Use non-sensitive test evidence: supply two short Vietnamese sources with a deliberate conflict and one missing fact; confirm outbound content first. Verify provider/model/usage and terminal response; unsupported facts or citations must be flagged. Dismiss/refresh mid-run and inspect the same request without sending it again. Review the unchanged draft, open the downloaded output, and verify the other account cannot read it. Record model, request IDs and outcome without prompts or keys. Only then extend to other roles/providers and Promotion after acceptance.

## P0 Multi-provider expansion — 06/12/2026

Nine-provider settings and fixed-host text-generation adapters. Default remains existing Groq, Google Gemini and OpenRouter Free. New providers require explicit comma-separated `OFFICE_AI_EXTENDED_FREE_PROVIDERS` on both Vercel and compatible Worker; UI lists disabled choices until both report support. Cohere, Mistral AI and NVIDIA NIM additionally require `OFFICE_AI_EVALUATION_MODE=1` with Vercel `VERCEL_ENV=preview` and Worker `OFFICE_AUTH_ENV=preview`. They are not automatically usable in production. Mistral free API entitlement must be verified separately: current Free mode does not include ordinary API calls. No trial keys assumed production-licensed.

Cloudflare model field is `ACCOUNT_ID/@cf/openai/gpt-oss-20b` or `ACCOUNT_ID/@cf/openai/gpt-oss-120b`; account ID must be 32 lowercase hex chars, token scoped to Workers AI. The adapter strips account ID from outbound model and builds a fixed HTTPS path. Z.ai accepts only explicitly listed Flash candidates, subject to account entitlement. Cohere uses its OpenAI compatibility endpoint; embedding/rerank/audio capabilities are not included. SambaNova, NVIDIA and Mistral use fixed chat endpoints. The current two-slot design, D1 quota, approval expiry, AES-GCM storage, no automatic paid fallback and ambiguous-result hold remain. No D1 schema change required for this provider expansion. No credentials, feature flags, remote Worker changes or live inference included. Verify account-side zero-cost hard limits and permitted usage before enabling each provider; never add payment details to satisfy activation. Exact CI and Preview required.

## P0 connection-test quota separation
Additive D1 migration `migration-ai-connection-tests.sql`, separate owner-bound smoke-test ledger, exact fixed test prompt, no task daily quota consumption, 2 test requests per owner per rolling minute and 12 globally per rolling minute (each may make at most two approved provider attempts). Existing task caps unchanged. Provider quotas and Free Only remain. Enable `OFFICE_AI_TEST_QUOTA_ENABLED=1` on Worker only after isolated D1 acceptance and then on Vercel. Preserve old behavior until activated. Do not clear old reservations, bypass provider limits, or claim live acceptance from fixtures. Rollback: disable Vercel flag first; leave Worker flag on for old test recovery until drained; do not delete table. 

## P0 connection-test open mode (owner-approved)
Remove website-owned per-minute owner and global count limits from the separate connection-test ledger. No application daily or minute test cap; ordinary task quotas unchanged. Keep Google session authorization, expiring Free Only approval, fixed probe, explicit manual consent, distinct request IDs, lease-fenced finish, owner separation, collision guards, provider rate limits and no ambiguous replay. Existing test ledger and flag remain; no new D1 migration. Older Worker rate-limit response remains supported for rollback. This intentionally increases potential D1 writes and provider usage; the user requested open testing. No automatic loop or paid calls enabled.

## P0 open task quota (owner-approved)
Enable `OFFICE_AI_TASK_QUOTA_UNLIMITED=1` on the production Worker only after CI and isolated D1 acceptance. This removes daily owner/global request-count caps for saved and unsaved tasks across all twelve agents; the independent test ledger remains open. No new migration, no deletion/reset of existing ledger, and no changes to provider access, Free Only approvals, authentication, manual consent, idempotency, leases, review, workflow feature gates or provider rate limits. Status uses explicit `appRateLimited:false`, null caps and no artificial remaining count. Both settings and Agent UI accept this only on a verified server response. Existing capped policy remains available for rollback; provider and infrastructure usage can increase and must be monitored. Never claim unlimited provider calls or zero-cost beyond verified entitlements.

## Groq 403 transport compatibility
User reported Groq Playground works while Production requests are rejected with HTTP 403 in about 30–36 ms. Existing urllib client used a generic User-Agent, a reported Groq edge compatibility issue. Add truthful application User-Agent only for Groq and fixed-code diagnostics for explicit Groq model permissions, terms, model decommission and exact edge 1010. Never expose upstream body, secrets, raw error messages or retry denied requests. Retain original endpoint, model, credential, approval and 429-only fallback policy. Root cause not yet verified with the user's API key; fixture pass is not live success. No provider gates or billing changes.

## P0 nine-provider integration modes
Explicit task/test capability intersection on both web and Worker; allowlisted evaluation probes cannot carry real tasks, workflow data or fallback task traffic. Fixed probes require the independent test ledger, expiring approval, explicit owner consent and a new request ID. Existing roles and encrypted vault unchanged; no migration. Activate Z.ai and Cloudflare Workers AI for approved free task routes; Cohere, SambaNova, NVIDIA NIM for approved probes only; Mistral remains disabled without verified no-cost entitlement. See FREE_PROVIDER_SETUP.md for official source distinctions and rollback. No live provider call from fixture results.

## Model switch without re-entering stored API key
Same provider, owner, role and slot only; Cloudflare must preserve the account segment. Explicit Free Only confirmation and revision CAS remain; no DB migration or new entitlement. UI uses safe metadata to distinguish reuse from new-key requirement; model changes invalidate prior approval snapshots and require new saved approval. Tests exercise all nine adapters' vault paths, distinct slots, account boundaries, stale revisions and UI password clearing. No live secrets or inference used.

## Request recovery and explicit manual resend
The gateway exposes recorded=true only on a matching fenced ledger finish; review is a terminal outcome, not a pending request. Settings and Agent reconcile a pending ID on reload/refresh and once after uncertain results via read-only owner status, with bounded client timeouts. Users can explicitly submit identical content again under a new UUID after fresh consent even if prior state is unknown/reserved; the button and consent warn of additional provider quota. Same-ID replay remains forbidden by the ledger, no automatic inference retries, no billing or provider policy changes. Existing workflow stages retain their immutable IDs and require review before advancing. Old unsaved outcomes remain ledger metadata only. No migration or modification of existing request rows.

## V1.0 · Đợt tiếp theo theo Master Prompt — 07/12/2026

Checkpoint khi bắt đầu: GitHub `main` và [Production](https://ai-writing-office.vercel.app/) đều ở `2c53e41`; Vercel READY, Cloud health HTTP 200. [PR #29](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/29) là nhánh thử nghiệm. Tại `f03d3f8`, CI push Safety, Source Recovery và Mobile WebKit đã đạt; không coi các kiểm tra đó là xác nhận cho commit tiếp theo. CSS ở PR #28 được giữ riêng.

| ID | Ưu tiên | Phụ thuộc | Trạng thái | Bằng chứng và điều kiện tiếp theo |
| --- | --- | --- | --- | --- |
| V1-29-A | P0 | — | VERIFIED (CI/Preview, chưa live) | PR #29 chặn cấu hình chỉ được phép thử trước khi lưu kế hoạch; Python và JS kiểm tra cả kết nối chính/dự phòng. |
| V1-29-B | P0 | V1-29-A | IMPLEMENTED | `workflow-ui.mjs` đặt thời hạn chờ; sau phản hồi bị mất, đọc lại trạng thái bước gốc một lần. Nếu chưa xác minh thì khóa nút gửi và yêu cầu kiểm tra lại. Không tự gọi lại provider. `test_workflow_ui.mjs` kiểm tra kết quả đã lưu, chưa rõ, còn giữ lượt, lỗi đọc và đổi tài khoản. Xem CI và Preview theo commit trên PR #29. |
| V1-LIVE | P0 | V1-29-B | BLOCKED (chưa nghiệm thu live) | Preview cần Worker/D1/OAuth riêng và tài khoản được phép dùng model miễn phí. Kiểm tra mất phản hồi, mở lại cùng ID, bản nháp/duyệt/xuất và không lộ giữa hai tài khoản; không dùng secrets Production. |
| V1-DAG | P1 | V1-LIVE | TODO | Tái sử dụng kế hoạch bất biến, checkpoint và ledger; xác minh thứ tự phụ thuộc và ngân sách trước khi cho phép chạy DAG. |
| V1-EVIDENCE | P2 | V1-LIVE | TODO | Tìm nguồn thật và liên kết nhận định với Evidence Pack đã duyệt. |
| V1-HANDOFF | P3 | V1-EVIDENCE | TODO | Nghiệm thu luồng biên tập, xuất file và trạng thái 3D đúng dữ liệu; giữ nguyên giao diện hiện tại. |

- **V1-PREVIEW-AUTH · P0:** Tách đăng nhập theo môi trường để thực hiện V1-LIVE: Production giữ nguyên tên miền/tài khoản; Preview chỉ dùng alias nhánh và danh sách tài khoản thử được cấu hình rõ. Đã xác minh Worker mang tên `-preview` thực tế là production, nên không kết nối hoặc chỉnh Worker/D1 đó. Các ca khóa sai host/môi trường, xác minh email và ký HMAC theo phạm vi nằm trong `test_google_gateway.py`. Nghiệm thu OAuth/provider thật và phát hành vẫn chưa đạt; xem quy trình mới trong `RELEASE_CHECKLIST.md`.

### P1.7 · Native Search and Deep Research acceptance
- **P0 local safety:** Exclusive per-index crawl, bounded request deadline and reason codes implemented. Retention, broader live crawl and network controls remain open.
- **Live gate:** One-page IANA smoke runs separately from deterministic fixtures. No Research feature activation until end-to-end evidence, hosting and owner-isolation gates pass.
- **Next integration:** Offline web evidence with a separate schema → read-only Sofia handoff → scoped remote Research only after acceptance. Keep the existing Queue and AccountGateway.

## P1-A checkpoint

P1-A candidate includes assisted tool selection, bounded offline execution and explicit versioned append. Leave the release and live model acceptance open. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).

- [x] Harness candidate: ready-task critical-depth ordering, efficient bootstrap / polling, owner-scoped statistics cache, request spans, and equivalent D1 reads.
- [ ] Establish representative Production end-to-end P50/P95 and per-provider quota-aware parallelism; retain hard concurrency limits and existing approvals. Evaluate transport reuse and streaming separately before any rollout.
