# Trạng thái dự án — 04/12/2026

## Mốc Production hiện hành

- Website: https://ai-writing-office.vercel.app/ — Deployment `dpl_AjPfptXr2jqokvSAAyjXmAj8k8Xf`, READY.
- Commit Production: `f2c0eb51b221ce55117c326aa5ac85f6ccc13190`, nhánh `ui/cloud-workspace-polish-20261204`. Build Vercel ngày 04/12 xác minh offline 142/142 tài nguyên public; có liên kết Download, Cloud UI mới, cấu hình AI và Hybrid.
- Các checkpoint main cũ, Hybrid, Live AI, V1 readiness và Download đều là tổ tiên của commit này. Repo cleanup kế thừa chính xác commit Production; toàn bộ cây `web/vercel-office/` và `desktop/`, `backend/`, `services/` được bảo toàn byte-for-byte.
- Luồng AI thật còn khóa (enabled:false trong kiểm tra ngày 04/12), các giới hạn và phê duyệt vẫn bắt buộc. Không đánh đồng build thành công với nghiệm thu đăng nhập, cài Windows sạch hoặc orchestration AI thật.
- Xem REPOSITORY_CLEANUP.md để biết phạm vi dọn, nguồn build, phục hồi và những phần còn giữ.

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
