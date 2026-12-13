# Integration release · 13 December 2026

Current integration scope, requirement statuses, validation and release receipts are tracked in [Final integration checkpoint](FINAL_INTEGRATION_20261213.md). Earlier entries below are historical and do not supersede that scoped matrix.

---

# P1-B offline Statistics pilot · 2026-12-13

Production `8ebafd0` verified one approved offline Statistics step after its app tab closed. Full P1-B and wider program remain partial; see [P1-B background acceptance](P1B_BACKGROUND_ACCEPTANCE.md) and [master matrix](MASTER_ACCEPTANCE.md).

---

# Native Search Harness · 2026-12-11

Production `a0021c7` (PR #82) is READY. Sofia Native Search → Mia completed 2/2 actual nodes and survived reload. Search used zero model tokens; Mia returned HTTP 200 with 1,200 tokens total. Current coverage is one imported public snapshot; no query-time crawl. Human citation-format review remains required because the draft used the full source ID rather than the excerpt ID. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md) for CI, source/packet/request evidence and rollback. Runtime mesh animation remains pending; older local-only notes below are historical.

---

# P1 Unified Harness · 2026-12-10

Unified Harness is live on Production at 2eeafab after PR #76, with seven scientific adapters, real Gemini output and 8/8 persisted workflow acceptance. Native Search remains local-only and mesh animation is not yet driven by runtime state. Historical Decision Intelligence P1.1 status below is a separate milestone. See [acceptance](P1_HARNESS_ACCEPTANCE.md).

---

## Unified Harness observation

At the H0 audit the live alias matched main at `6ecf0bd`. PR #67 was still a candidate; older deployment IDs below are historical test records. Modal GPU is not activated. See [Unified Agent Harness](UNIFIED_AGENT_HARNESS.md).

# P1.1 v2 — đã phát hành, nghiệm thu lõi thành công

Production `0e23e2b` đã READY. Đã xác minh Google login; Local/Clef phân loại và chọn nhân sự; liên kết quyết định → Emma/Cohere; bản nháp và lịch sử sau reload; cổng duyệt buộc xác nhận rồi Áp dụng. Mẫu dịch sau PR #66 đã trả tiếng Anh. Phân tích sâu Atlas bị provider Gemini trả HTTP 503 (`provider_unavailable`), kết thúc review và không tự gửi lại; chưa chứng nhận thành công engine này. Jev trả phí và Modal GPU chưa kích hoạt. Bản nháp vẫn cần duyệt chất lượng.

108 mẫu Clef native và 26 kiểm tra D1 biệt lập là các bộ bằng chứng riêng, không thay thế nghiệm thu ứng dụng. Chi tiết: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md), [P11_AUTHENTICATED_ACCEPTANCE.json](P11_AUTHENTICATED_ACCEPTANCE.json), [P11_RELEASE_CHECKPOINT.json](P11_RELEASE_CHECKPOINT.json).

Bằng chứng v1 được giữ tại [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); checkpoint v2 ở trên là trạng thái hiện hành.

# Checkpoint hiện hành — 09/12/2026

Nguồn chuẩn: main. Production được xác minh READY tại `1b7eed41a98e72b9b9ceaa9bcdcd42e25c85d7cb` (PR #39, dpl_DSESwmtb758sQAGrkJQRRyHqiKf2). Bản trước `3ff1869` (PR #38, dpl_Czq2wTVydBoHbKyA5BgJ71gxskFb) giữ để rollback. Đây không phải nghiệm thu V1.0 Official.

- PR #34: tối ưu prompt và loại context trùng chính xác, đã merge; chưa đo token thực tế.
- PR #35: quota Clef theo lỗi provider, thay cap 20/ngày, đã merge và Worker đã cập nhật; vẫn cần inference thật.
- PR #36: Jeeves Modal adapter và consent riêng, đã merge và Production READY. Hai secret có trên Production; Modal chưa bật (ENABLED=0, COST_APPROVED=0); chưa có GPU acceptance.
- PR #37: sửa OAuth start từ deployment host, 4 CI jobs PASS, đã merge; chưa nghiệm thu phiên Google thật.
- PR #38: vòng đời gợi ý Jev/Modal dùng chung; không đổi chính sách chi phí, lưu trữ hay tài nguyên giao diện.
- PR #39: deployment host chính xác có thể hiện nút bắt đầu đăng nhập; callback Production chỉ về tên miền chính. Đã mở Cloud bằng phiên thật có sẵn, tải lại giữ phiên và thử gợi ý nội bộ ra Atlas/Mia/Emma trong khi điều phối tắt. Chưa thử đăng nhập mới/thu hồi phiên hoặc gọi Clef, Modal.
- Primary Cloud giữ người dùng và dữ liệu; Second chỉ quyết định Clef. Hai hệ thống không thay API riêng của Agent. Giữ Free Only và không tự chuyển GPU.
- Desktop pin 0.30.1 Windows x64; chưa signed/chưa clean-machine acceptance.
- 4 nhóm tệp trùng bytes có ranh giới build/authoring; không xóa chỉ vì hash giống.
- Roadmap duy nhất cho công việc mới: [TASK_BOARD.md](TASK_BOARD.md); quy tắc cấu trúc: [MAINTENANCE.md](MAINTENANCE.md); chứng cứ: [TEST_REPORT.md](TEST_REPORT.md).

**Nội dung bên dưới là lịch sử, không phải trạng thái live.**

# Trạng thái dự án — 04/12/2026

## Production V1.0 RC

- Production now serves `f4e29fff5d25b02a7ace7c4617fbdb1620d8070a`; PR #5 merged, all three main workflows passed. Worker `1.0-rc-google` deployed, four additive D1 tables installed, quick_check ok. See RELEASE_CHECKLIST.md for rollback and acceptance scope.
- RC2 branch adds manual 12-role selection/handoff without automatic inference. Official remains blocked: no `OFFICE_AI_*` configuration, no live provider/OAuth workflow, native Windows clean-install and full integration pending. Do not claim official release.

## Checkpoint sau merge và dọn dẹp

- Người dùng yêu cầu merge PR #4 và dọn dẹp. PR đã merged tại `ea6fa1d33b7b8c61f555ed3c5c2565a133273b28`; nhánh `work/v1-p0-recovery-20261204` đã xóa trên GitHub, có thể Restore branch tại PR.
- Safety CI main [47316820301](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47316820301) SUCCESS. Mã PR `4e82c3e` đã có cả push 47315132198 và PR 47315140981 SUCCESS: 166 Python, 24 Node tests,20 assertions evidence/retrieval và 151 public assets. Không chạy lại thủ công các test đã đạt.
- Vercel tự deploy main sau merge: Production `dpl_5L7k541N6JkpyQaNziwCpo18EpBh` READY ở checkpoint ứng dụng ea6fa1d. Root, Download, AI và Cloud health HTTP 200; AI enabled=false/freeOnly=true; Cloud configured=true. Health không chứng minh OAuth hai tài khoản hoặc AI thật.
- Giữ deployment `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg`/code 97d30d9 làm rollback, giữ Preview và bộ cài/checksum đã phát hành. Không promote Preview, không thay Worker/D1/Google hay kích hoạt provider.
- Dọn 5 worktree đã tích hợp, các nhánh local đã hợp nhất, build/package/probe/log QA tạm; workspace chính còn main và sạch. Lịch sử các nhánh công việc riêng được lưu dưới archive refs local trước khi bỏ nhánh; mã đã tích hợp có trên main. Tệp người dùng upload không thay đổi.
- Source renderer đã port và candidate đã qua WebGL/palette/12agents/pause-resume ở CI. Bundle public vẫn giữ nguyên; candidate chưa được chấp nhận thay bundle.
- Một Agent mới là thư viện checkpoint/consent/review có 13 integration test với HTTP giả; chưa tích hợp API/UI hoặc inference thật. Cấu hình Gemini/Groq/OpenRouter Free vẫn thiếu khóa và phê duyệt account/model.
- Preview Cloud của checkpoint 4e82c3e trả 503 vì scope env nhánh cũ; Production Cloud health trả 200 nhờ cấu hình Production hiện hành. Không dùng hai kết quả này thay cho nghiệm thu Cloud biệt lập.
- Tiếp tục các mục chưa đạt tại TASK_BOARD.md và RELEASE_CHECKLIST.md. Các cập nhật chỉ ở tài liệu sau checkpoint này không đổi cây mã ứng dụng đã kiểm thử; chưa gọi dự án là V1.0 Official.

## Các báo cáo dưới đây là lịch sử, không phải trạng thái deployment hiện tại.


## Bản hợp nhất UI + Backend + Download

Trạng thái mới nhất nằm trong UNIFIED_DOWNLOADS.md. Nhánh work/unified-downloads-20261204 đã gộp 04d1418 với aa25971 và khôi phục gateway Google/HMAC Production đúng SHA1 trước khi thêm routes. Điều kiện đối chiếu gateway đã được giải quyết; các ghi chú thiếu gateway bên dưới thuộc checkpoint trước.

- Preview dpl_B9mNcwffCdaWMRU9nCxByHUXV5yq tại https://ai-writing-office-ojdkqg393-hope-1091.vercel.app từ code `70f673b`: READY, build offline 141 assets. Đã quan sát trang Download và login gate trên trình duyệt.
- 144 Python tests trong Safety CI và Source recovery CI tại `70f673b` đạt. Windows Edge fixture Download đạt; Windows build/publisher đều SUCCESS; bản0.30.1 có bộ cài EXE thật, checksum và Release tải trực tiếp (xem UNIFIED_DOWNLOADS.md).
- Có Download center theo phiên Google đang dùng, shortcut Desktop sau đăng nhập, liệt kê Releases/Actions thực tế với checksum/hạn sử dụng/lịch sử build.
- Pipeline Windows xuất bản bộ cài thật và catalog bất biến; generic all-workflow publisher cần được đưa lên default main để tự kích hoạt cho mọi workflow. Catalog API vẫn đọc artifact của tất cả workflow.
- [PR #3](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/3) là ứng viên tích hợp duy nhất, thay PR #2 đã đóng; không xóa nhánh hay deployment lịch sử. Production chưa promote, Worker/D1/OAuth config không thay đổi. Luồng AI thật và nghiệm thu Windows sạch vẫn chưa hoàn tất.


Đây là checkpoint phát triển, chưa phải V1.0 Official. Các báo cáo MILESTONE cũ là lịch sử; trạng thái hiện tại dưới đây được ưu tiên.

## Đã kiểm tra thực tế

- Production vẫn là `dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs`, READY, không có Git SHA trong metadata. Website và Hybrid trả HTTP 200. `/api/ai-live` báo `enabled:false`, `freeOnly:true`; `/api/cloud` báo configured nhưng chưa chứng minh đăng nhập thực tế.
- Nhánh nguồn mới nhất được chọn là `hybrid/source-stabilization-v30` tại `f7f88cf`; main vẫn ở `694f63f`. Mọi thay đổi checkpoint này ở `work/v1-readiness-20261204`.
- Cloudflare có Worker và D1 đang dùng. Đã đọc bindings và schema, không đọc bản ghi người dùng, không đọc giá trị secret. Chưa có bảng quota AI/device. Không áp migration hay thay đổi OAuth.
- Windows 0.30.1 có artifact từ workflow thành công 47152593262. Windows Edge đã kiểm tra chọn thư mục và đọc TXT/DOCX/XLSX/PDF tổng hợp. Chưa kiểm tra cài/gỡ trên Windows sạch, ký mã hay quyền thư mục NTFS native.

## Đã triển khai mã và kiểm thử tự động

- `/api/cloud` trong Git đã nối trực tiếp account AI/device, giữ cookie scoped `/api/cloud`, cùng origin và mặc định tắt tính năng. Không còn phụ thuộc patch build để thêm routes.
- Chặn đường live cũ bỏ qua Free Only/consent. Router chỉ fallback sau 429 rõ ràng; không gửi lại sau kết quả chưa xác định. Từ chối output không hoàn tất/quá giới hạn và model OpenRouter trả phí.
- CLI xuất ghi chú bằng chứng thật DOCX/Markdown/LaTeX/BibTeX sau chọn bằng chứng và xác nhận SHA256 của nội dung. Không gọi đây là bài báo do AI viết hoặc nguồn đã kiểm chứng độc lập.
- Build Vercel kiểm tra 126 tài nguyên đã lưu, không tải từ Production. Đóng gói chỉ tệp được Git theo dõi, loại tệp private chưa commit, kèm manifest SHA256. Khôi phục ba tệp nguồn UI đúng SHA1 từ kho maintenance.
- 103 Python tests; 18 Node tests; 8 evidence-review và 12 folder-retrieval assertions đạt. Chi tiết trong TEST_REPORT.md.

## Còn bị chặn hoặc chưa triển khai

- Không có cấu hình provider/account AI được duyệt trên Vercel. Không gọi AI thật, không bật cờ, không chứng minh quota nhà cung cấp hay luồng AI end-to-end.
- Mã Cloud/OAuth trong Git khác bản Production HMAC/Google; không được thay thế Production bằng nhánh này. Một số nguồn build lịch sử còn thiếu/truncated và bundle 3D rebuild khác bytes.
- DAG mới chạy chuẩn bị cục bộ rồi dừng trước tác vụ bên ngoài. Chưa có orchestration 12 AI thật, đồng bộ task/evidence giữa thiết bị, semantic research hay PDF export.
- Code commit `2b30052` đã vượt qua Safety CI (push và PR) và Source recovery CI; đã xác minh build/package từ checkout riêng. Chưa tạo Preview cho checkpoint vì automatic approval review yêu cầu target ngoài Production tường minh nhưng API không nhận target=preview. Không promote Production; chi tiết trong TEST_REPORT.md.

Bằng chứng audit: baseline-audit-20261204.json. Rollback và tiêu chí phát hành: DEPLOYMENT.md và RELEASE_CHECKLIST.md.

Native Search remains a local candidate, separate from Production. The index and read-only tools do not automatically retrieve sources for live Agents.

## P1-A checkpoint

P1-A is a feature-gated branch candidate. The released Manual Harness, canonical Production and provider configuration are unchanged. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).

### Harness performance candidate
See [PERFORMANCE_BENCHMARK.md](PERFORMANCE_BENCHMARK.md) for fixture timing, exact response checks and approval-preserving limits. Provider streaming and background execution are not enabled by these changes.
