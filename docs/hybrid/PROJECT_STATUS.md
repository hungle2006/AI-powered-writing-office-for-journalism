# Trạng thái dự án — 04/12/2026

## Mốc Production hiện hành

- GitHub `main` và Production cùng ở `97d30d972434d86d1dc2ba230115b1b8d901b191`. Deployment `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg` READY. Build offline xác minh 151 tài nguyên.
- Safety CI baseline [47308511889](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47308511889) lỗi ở assertion màu WebGL cũ. Source recovery [47308511724](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47308511724) đạt.
- Endpoint AI đang tắt và Vercel chưa có cấu hình `OFFICE_AI_*`. D1 có schema Google/project/agent hiện hành, thiếu migration quota/thiết bị. Hai migration đã qua thử nghiệm SQLite cục bộ trên dữ liệu mẫu và chạy lại an toàn.
- Theo dõi thay đổi, phụ thuộc và điều kiện nghiệm thu tại [TASK_BOARD.md](TASK_BOARD.md) và [PR #4](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/4).

## Tiếp tục từ b5a929b

- Xác minh lại Safety push 47311249579 thành công, PR #4 Draft không xung đột. Preview đúng b5a929b vẫn READY; Production giữ 97d30d9.
- D1 disposable 0c445cdc-ca4b-46ab-a337-9d8324485e0b đạt 27 kiểm tra bằng module dispatch/quota/device thật với phiên giả lập, rồi đã xóa. Không tạo public Worker, không thay OAuth, không gọi provider. Bằng chứng d1-acceptance-20261204.json.
- Preview /api/cloud trả 503: Cloud preview gắn nhánh lịch sử, secrets Google chỉ ở Production. Đây là blocker tích hợp dù Preview build READY.
- Người dùng chọn Gemini Free, Groq Free và OpenRouter :free. Chưa có khóa/account/model được xác nhận nên không bật AI.
- Đã port camera, alpha, ngày/đêm và scheduler từ runtime sang authoring. Candidate dựng lặp lại, 2 kiểm thử camera đạt; CI riêng sẽ kiểm tra render. Giữ nguyên public bundle, chưa chấp nhận candidate để phát hành; xem SOURCE_PARITY.md.

- Thêm thư viện một Agent qua account gateway, giữ lượt thực thi SQLite, draft/provenance và duyệt đúng hash. 13 integration test với HTTP giả đạt trên mã ghép; chưa gắn API/UI hay gọi provider thật.
- Sửa kiểm tra thời hạn/khóa ngay trước primary và fallback; 4 ca mới đạt trong nhóm account 24. Mẫu cấu hình cả 3 provider giữ tắt; xem FREE_PROVIDER_SETUP.md.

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
