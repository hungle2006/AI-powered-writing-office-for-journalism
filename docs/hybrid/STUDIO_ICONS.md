# Icon AI Writing Office

Bộ icon thao tác dùng SVG 24 × 24, nét 1,65, đầu và góc nét bo tròn; trên màn hình dùng 15, 17 hoặc 18 px theo vị trí. Mỗi SVG dùng `currentColor`, được ẩn khỏi cây trợ năng nếu chỉ trang trí. Nút chỉ có icon giữ tên thật (`aria-label`); các nút có chữ giữ nhãn và vùng bấm hiện tại. Không sửa Google logo, hình minh họa hay nhân vật 3D.

| Màn hình | Nhóm đã rà |
| --- | --- |
| Tổng quan | Lịch, bản thảo, tài liệu, duyệt, đội ngũ, nút viết |
| Văn phòng 3D | Cài đặt dock, đóng đội ngũ, nhãn mô phỏng |
| Bàn biên tập | Đọc bản thảo, Markdown |
| Agent + Harness | Quay lại, chuyển bước, làm mới, tải bản nháp |
| Cấu hình AI | Nhảy đến phần thử, kiểm tra trạng thái |
| Cloud | Chạy công cụ khoa học, tải kết quả |
| Không gian tệp | Phân tích, tải JSON, sao chép, mũi tên điều hướng |
| Download | Làm mới, đăng nhập Cloud |
| Điều hướng chung | Lưới Tổng quan, Cloud và Download; giữ chỉ báo, menu Thêm và chuyển động đã kiểm tra |

Không thêm font icon hay thư viện. SVG được chèn vào HTML để vẫn hiển thị trong bộ offline; phần điều hướng vẫn dùng module riêng có sẵn. Chỉ sửa icon hiển thị và CSS căn icon, không sửa sự kiện, xác thực hay dữ liệu.
