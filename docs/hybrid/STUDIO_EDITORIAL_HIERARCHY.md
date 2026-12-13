# Bố cục theo trọng tâm · AI Writing Office
Baseline: `8b731630db859fe43d16d2c6b6a9a8f9e25d9ea1`, Vercel Production `dpl_fNcYUWEtrFve8uc65umyJGJpKifx`.

## Vì sao bố cục thay đổi
[Linear](https://linear.app/now/behind-the-latest-design-refresh) nhất quán hóa tiêu đề và giảm cường độ của các khối phụ. [Notion](https://www.notion.com/help/intro-to-workspaces) phân biệt điều hướng với vùng làm việc. [GOV.UK](https://design-system.service.gov.uk/components/button/) dành nút chính cho bước chính. Đây là nguồn tham khảo nguyên tắc, không sao chép giao diện hoặc tài sản thương hiệu.

| Không gian | Điểm nhấn và vị trí |
| --- | --- |
| Tổng quan | Bắt đầu viết vẫn là hành động chính. Thêm ba lối tắt có biểu tượng riêng sau các thẻ số liệu: giao việc, chuẩn bị tệp, mở thư viện. |
| Văn phòng 3D | Nút Toàn cảnh dễ tìm trong thanh điều khiển; chế độ tiết kiệm GPU đang bật có dấu hiệu riêng. Không chỉnh mô hình và camera. |
| Bàn biên tập | Dấu nhấn ở đầu vùng Chuẩn bị; tiêu đề khu Đọc và duyệt tách khỏi nội dung bản thảo, không di chuyển nút chạy. |
| Cấu hình AI | Nhấn kết nối chính; cấu hình dự phòng đóng có nền dịu hơn, không đổi quyền hay chọn model. |
| Agent | Nhấn vùng nhập nhiệm vụ khi đã đăng nhập; giữ bố cục Google/Harness vừa nghiệm thu ở màn đăng nhập. |
| Harness | Bước được chọn dễ thấy cạnh tiêu đề nội dung. Giữ thứ tự 3 bước, điều kiện phê duyệt và trạng thái lưu. |
| Cloud | Phân định rõ khối đăng nhập; công cụ khoa học đang chọn có dấu hiệu riêng. Không đổi Google OAuth, Native Search hay dữ liệu. |
| Không gian tệp | Tạo điểm nhìn cho vùng chọn tệp và tiêu đề chuẩn bị phân tích; giữ dấu hiệu kéo thả và xử lý cục bộ. |
| Download | Nhấn thẻ yêu cầu đăng nhập và khối bộ cài; phiên bản cùng dung lượng dùng chữ số thẳng hàng. |

## Phạm vi kỹ thuật
Một stylesheet trình bày, một nhóm lối tắt tĩnh. Không thêm thư viện, tải tài nguyên ngoài, truy cập mới, nhà cung cấp, chức năng trả phí, hay chỉnh bộ máy thực thi. Link lối tắt mở chính các tuyến đang hoạt động. Thứ tự dùng bàn phím, trạng thái ẩn/hiện và các nhánh xác thực không bị CSS thay thế. Không coi ảnh hoặc bài kiểm tra tự động là chứng nhận WCAG đầy đủ.
