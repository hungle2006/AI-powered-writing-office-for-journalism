# P1.7 · Tra cứu thư mục có duyệt (cục bộ)

Chạy từ thư mục gốc repo bằng Python. Đây là metadata đăng ký, không phải toàn văn hoặc bằng chứng thực nghiệm. Không dùng dữ liệu cá nhân hay đoạn tài liệu chưa được phép trong truy vấn.

1. Lưu kế hoạch truy vấn để đọc trước, chưa có kết nối mạng:
   `python -m services.local_engine.research_cli prepare crossref "health literacy libraries" --limit 3`
2. Sau khi kiểm tra registry, câu truy vấn, số lượng, chuyển JSON từ bước 1 vào stdin của `python -m services.local_engine.research_cli search --approve HASH`. Dùng đúng `approval_sha256`. Thay đổi truy vấn làm hash không còn hợp lệ. Có thể dùng `pubmed` thay Crossref khi chuẩn bị kế hoạch riêng.
3. Lưu catalog trả về và chọn đúng các mã `ref-…`, tối đa 5. Truyền catalog qua stdin của `python -m services.local_engine.research_cli select ID1 ID2`; bước này không gọi mạng. Chỉ thông tin đã chọn mới được cân nhắc để dùng tiếp, chưa được đưa vào AI hay Cloud.

Không thêm hoặc đoán DOI nếu registry không trả. HTTP lỗi/hết giới hạn dừng ngay, không tự gọi lại. Kiểm thử repository dùng fixture; mạng thực cần được xác nhận trên môi trường được phép trước khi gọi đây là nghiệm thu live.
