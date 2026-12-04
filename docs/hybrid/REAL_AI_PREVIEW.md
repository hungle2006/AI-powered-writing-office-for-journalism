# Real AI Engine và Free Only

`/api/ai-live` là kênh operator riêng. Production trả `enabled:false` tại baseline 97d30d9. Tùy chọn cấu hình từng Agent trong trình duyệt chỉ là tham chiếu model/provider, không phải thông tin xác thực.

Kênh theo tài khoản gọi `ai_account_status` qua POST `/api/cloud` bằng phiên đăng nhập Google. Hệ thống phân biệt thiếu cấu hình, phê duyệt Free Only hết hạn, thiếu thông tin xác thực, sổ quota không sẵn sàng và hết quota. Trạng thái sẵn sàng nghĩa là có cấu hình được duyệt và sổ quota ứng dụng còn chỗ; trạng thái này chưa xác minh kết nối với nhà cung cấp. Cả hai kênh đều cần xác nhận trước khi gửi dữ liệu; chỉ chuyển provider sau lỗi giới hạn 429 rõ ràng. Kết quả chưa xác định được giữ để kiểm tra thay vì gửi lại.

Để nghiệm thu một Agent, cần chọn tài khoản/model miễn phí đã được phê duyệt, cấu hình bí mật ở phía server, kiểm tra Worker và migration sổ quota trong môi trường biệt lập, sau đó chạy yêu cầu thử được người dùng cho phép. Hạn mức trong phản hồi là hạn mức ứng dụng D1, không phải số dư miễn phí do provider báo về. Hiện tại cấu hình Vercel chưa có `OFFICE_AI_*` và D1 đang phục vụ chưa có sổ quota.
