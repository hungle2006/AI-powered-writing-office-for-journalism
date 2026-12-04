# Trạng thái dự án — 04/12/2026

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
