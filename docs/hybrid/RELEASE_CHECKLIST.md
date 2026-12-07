# Merge và release gates · 04/12/2026

## PR #4: đã hợp nhất

- [x] Mã PR 4e82c3e đã qua Safety push 47315132198 và PR 47315140981; Preview đúng head READY.
- [x] Người dùng yêu cầu merge và dọn dẹp; đã chuyển Ready và merge bằng API với expected head SHA. GitHub chấp nhận, không bỏ qua kiểm tra hoặc force main.
- [x] Merge checkpoint ea6fa1d; Safety CI main 47316820301 SUCCESS.
- [x] Vercel tự deploy main; Production checkpoint ea6fa1d READY, root/Download/AI/Cloud health HTTP 200. AI giữ tắt.
- [x] Nhánh PR đã xóa sau merge; worktree/build/probe QA tạm đã dọn. Giữ rollback 97d30d9, Preview, artifact và dữ liệu đang phục vụ.

Đây là merge bản sửa đã kiểm thử theo yêu cầu người dùng, không phải chứng nhận V1.0 Official. Những cập nhật dọn tài liệu sau merge không thay cây mã ứng dụng đã được CI xác minh. P0.2 giữ public bundle hiện tại; xem SOURCE_PARITY.md.

## Production V1.0 RC — 04/12/2026

- PR #5 merged with explicit owner authorization at `f4e29fff5d25b02a7ace7c4617fbdb1620d8070a`. Vercel deployment `dpl_CWVUdhJgKFBahXUMaeY8cJWcDtq9` READY, official domain mapped, root/Agent/settings/devices/evidence/downloads and health HTTP 200. All three main workflows succeeded (47373508093, 47373507941, 47373507661).
- Worker Google version 16 (`f33f2d0e-f977-46ff-a966-0aa3d66d5be7`) active 100%, Cloud health `1.0-rc-google`. Four additive D1 migrations applied after isolated acceptance; existing schema preserved, foreign key check zero, quick_check ok. Previous Worker version 15 (`30b5f354-7211-47ae-a442-8f2191507e5e`) and Vercel deployment `dpl_6GXwRhD6daQypzAWXzK3Y8WBFMwi` retained. Do not restore DB over new user data.
- RC2 candidate: 12 selectable roles and manual draft handoff, explicit fresh consent per call, no autonomous orchestration. Missing provider credentials, live OAuth/AI acceptance and native Windows acceptance remain release blockers for Official.

## PR #5 — historical candidate scope

- Recovered Google/HMAC contract into separate `worker-google.mjs` (production/preview explicit environment and owner email allowlist; no secrets or live identity copied into code). Existing Worker remains deployed. Candidate disables legacy AI creation at both gateways and preserves history. Additive `migration-google-contract.sql` and synthetic contract tests; actual OAuth/provider/native Windows acceptance remains open.

- Candidate adds unified gateway, saved tasks/reviews, dashboard, local DAG/memory/research libraries, editor, 3D status and manual Desktop evidence bundle. Feature-level tests are not live acceptance.
- [ ] Verify exact final head CI and Preview; confirm security regressions and browser fixtures.
- [x] Recovered serving Google/HMAC contract in separate candidate `worker-google.mjs`; explicit environment/allowlist and no legacy inference. Deployed later as above.
- [x] 23 remote D1 checks using candidate dispatch, synthetic Google assertions, persisted tasks/reviews, ownership and migration reapplication. [Report](d1-rc-acceptance-20261204.json). Disposable DB deleted.
- [ ] Actual deployed HTTP/OAuth acceptance using separate preview credentials and database. Existing Vercel Preview has no scoped Worker/Google config; no OFFICE_AI_* environment configured. Do not promote an incomplete workflow.
- [ ] Add durable request recovery, retention/deletion policy, account-scoped editor storage, Web/Desktop pipeline integration and native Windows acceptance.

## V1.0 Official: chưa đạt

- [x] Có baseline/rollback Production 97d30d9, deployment dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg.
- [x] Đã khôi phục gateway Google/HMAC trong Git; không đổi thông tin Google Production.
- [x] Migration chạy lại, dữ liệu cũ, quota đồng thời, hai phiên giả lập và thiết bị đạt 27 kiểm tra trên D1 riêng, đã xóa sau thử nghiệm. [Bằng chứng](d1-acceptance-20261204.json).
- [ ] Worker biệt lập tương thích gateway, OAuth Google/public HTTP với hai tài khoản thật. Probe D1 không thay nghiệm thu này.
- [ ] Preview Cloud cấu hình biệt lập: hiện /api/cloud trả 503; OFFICE_WORKER_URL preview chỉ áp nhánh lịch sử v0.21.1-cloudflare-backend. Google secrets chỉ áp Production. Không sao chép cấu hình Production sang Preview.
- [ ] Tài khoản/model miễn phí Gemini, Groq, OpenRouter :free được xác nhận, khóa server, Free Only approval còn hạn, quota và consent thật. Danh mục env chưa có OFFICE_AI_*.
- [ ] Một workflow đầu vào → Agent thật → draft → kiểm chứng → duyệt đúng hash → xuất → đồng bộ → thu hồi được nghiệm thu.
- [ ] Durable live DAG/resume, Research nguồn thật, nghiệp vụ journalism/science, PDF và device task/evidence sync.
- [ ] Port chênh lệch source renderer và nghiệm thu render ứng viên trước khi thay bundle.
- [ ] Windows sạch: cài/gỡ, quyền NTFS native, dependency lock/ký mã và đồng bộ được phép.
- [ ] Profiling thiết bị thật, kiểm tra bảo mật và diễn tập rollback.
- [ ] Người dùng chấp thuận phát hành sau nghiệm thu; không tự promote Preview.

Migration bổ sung đã áp dụng theo yêu cầu triển khai RC; không áp thêm migration nếu chưa có nghiệm thu và quyền. Revert commit trong PR hoặc dùng deployment rollback; không reset/xóa tài nguyên đang chạy.

## RC3 role API vault candidate

- Adds 24 encrypted per-owner/per-role connection slots, AES-256-GCM with distinct Worker secret `OFFICE_AI_VAULT_KEY_V1`, revision CAS, metadata-only browser responses, user-confirmed Free Only approval for 30 days, same existing quota/idempotency, and saved route checks on every attempt. UI never persists plaintext keys; no key reveal/export.
- Requires isolated acceptance, additive `migration-ai-vault.sql`, separate generated secret stored only in Worker, and Vercel server flag `OFFICE_AI_VAULT_ENABLED=1`. Do not copy production key to preview; retain old Worker/gateway until validated. User must independently confirm provider billing is disabled/free-only; app quota is not provider balance. No paid fallback. Removing a key from app does not revoke upstream and encrypted historical backups may retain old versions; rotate/revoke upstream when appropriate.
- No live deployment or credentials configured by this commit. Existing env-based provider mode remains gated if vault flag is off.


## RC3 response diagnostics and configurable quota candidate

- Gemini socket timeout 40s, other providers 25s; Vercel cloud maxDuration 180s (requires supported project configuration). Connection smoke test omits the editorial system prompt. Gemini test/task budget 2048/8192; other provider test/task 256/4096. No streaming or native Gemini switch yet.
- HTTP/finish/usage/elapsed metadata projected only; no raw upstream body, hidden thinking, prompt, API key or result in diagnostic logs. Logs correlate by request ID, subject to platform retention. Visible partial text only for length finish and within 12000-character bound; never approve/persist/hand off as completed. Browser display only; reload may lose unsaved text and diagnostics.
- Worker caps remain 6/24 reserved attempts by default; operator may explicitly set both OFFICE_AI_OWNER_ATTEMPTS_24H=24 and OFFICE_AI_TOTAL_ATTEMPTS_24H=96 for 12/48 requests in rolling 24 hours. Valid even caps 6..48 and 24..192 with total >= owner. Invalid configuration fails closed. Old ledger CHECK(reserved=2) remains unchanged; primary-only still reserves two slots until separately tested schema/accounting migration. No quota reset, no new calls, no paid fallback. Recovery remains available after exhaustion.
- Rollout requires exact-head CI, Preview, verified Worker configuration and explicit authorization. Do not copy/decrypt or rotate existing vault key; preserve all existing rows. Actual Gemini success still requires user-approved live test under free provider limits.

### Native Gemini + recoverable opt-in drafts
Gemini uses native SSE with fixed HTTPS endpoint and API key header. No compatibility replay. Bounded SSE bytes, text, socket timeout and elapsed checks; thought/tool data excluded. For user-opted saved tasks, fenced monotonic checkpoints use existing draft field and ledger reserved state, not a schema change. Browser periodically reads owner-scoped task (4 seconds) during Gemini generation; not downstream SSE. No output saved without opt-in. Final incomplete text is review-only, no approval/editor handoff. Blocked terminal output clears checkpoint; abrupt process termination may leave an unverified reserved checkpoint. Other providers remain bounded non-streaming. Live provider/physical device acceptance still pending.

## PR #29 · Cổng nghiệm thu Preview biệt lập

**Không cấu hình theo tên tài nguyên.** Worker đang mang hậu tố `-preview` được xác minh có `OFFICE_AUTH_ENV=production`. Không dùng Worker hoặc D1 mà nó đang trỏ tới cho lần thử này. Không chỉnh bindings, OAuth, secret, cờ hoặc dữ liệu của Production.

1. Chuẩn bị một Worker mới với `OFFICE_AUTH_ENV=preview` và một D1 mới (đối chiếu ID khác D1 đang phục vụ). Áp dụng schema/migration trên D1 này; kiểm tra bảo toàn dữ liệu, phiên và giới hạn của Provider. Giữ xác thực OIDC của dự án, dùng khóa riêng nếu bật dự phòng HMAC và vault.
2. Dùng alias nhánh cố định của PR #29. Tạo OAuth client Google dành riêng cho Preview, đăng ký chính xác `https://<alias-nhánh>/api/cloud` và hai tài khoản thử được cho phép. Cài `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `OFFICE_GOOGLE_PREVIEW_HOST` (chỉ hostname), `OFFICE_GOOGLE_PREVIEW_EMAILS` và `OFFICE_WORKER_URL` chỉ cho nhánh Preview. Danh sách email phải khớp Worker. Không gửi bí mật qua chat hay lưu trong Git.
3. Xác minh health qua Vercel, thử đăng nhập bằng từng tài khoản, xác minh tài khoản khác bị từ chối. Bật vault/workflow chỉ trên Preview sau khi có Worker/D1 tương thích. Dùng một model Free Only đã được xác minh cho tài khoản thử; xác nhận nội dung gửi trước khi chạy.
4. Tạo quy trình, mở lại cùng ID sau phản hồi không rõ, duyệt và mở tệp xuất; xác minh tài khoản thứ hai không đọc được kết quả tài khoản đầu. Lưu mã request, trạng thái, kết quả và CI/Preview đúng commit, không lưu prompt hoặc khóa. Chỉ đưa lên Production sau nghiệm thu; giữ nguyên tùy chọn rollback và không xóa dữ liệu.
