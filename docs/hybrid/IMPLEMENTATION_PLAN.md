# Kế hoạch triển khai checkpoint 04/12/2026

1. Chọn nhánh f7f88cf sau đối chiếu main/UI/rollback và Production; giữ baseline đọc được.
2. Sửa các rủi ro có đủ điều kiện độc lập: replay lỗi provider, output không hoàn tất, đường live legacy, route chưa nối trong nguồn Git, package chứa tệp private và CI bỏ sót PR.
3. Bổ sung xuất định dạng thật từ Evidence Pack đã chọn/duyệt, giữ provenance và không tạo metadata khoa học giả.
4. Chạy regression; commit nhánh riêng, mở draft PR về hybrid/source-stabilization-v30. Không merge hoặc promote Production.
5. Sau khi parity auth/source được giải quyết: thử migration trong môi trường biệt lập, cấu hình provider đã duyệt và chạy một luồng AI thật trước khi mở rộng DAG.

Bước 1–3 đã thực hiện; bước 4 có kết quả trong TEST_REPORT.md và PR. Bước 5 bị chặn bởi cấu hình/quyền và yêu cầu nghiệm thu, không được thay bằng mock rồi công bố hoàn thành.
