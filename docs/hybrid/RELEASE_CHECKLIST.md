# Merge và release gates · 04/12/2026

## PR #4: điều kiện hợp nhất bản sửa có phạm vi

- [x] Head đã xác minh: b5a929b, base/main 97d30d9; không xung đột.
- [x] Safety CI push 47311249579 và PR 47311258927 thành công tại head trên.
- [x] Preview dpl_7psZ7kAFy4mMKN8sJc6zV6wAVtcw READY đúng head; AI HTTP 200 và vẫn tắt.
- [x] Giữ bundle giao diện, 12 nhân vật, hồng/navy, giọt nước 1080ms và Web Worker hiệu năng.
- [ ] Các commit tiếp theo phải có CI tại đúng head; Preview b5a929b không xác minh mã mới.
- [ ] Review và chuyển Draft sang Ready trước khi merge. Chưa có submitted review tại lần đọc này.
- [ ] Xác minh bảo vệ nhánh: rulesets API trả rỗng, legacy protection trả 403; chưa thể kết luận không cần approval/check khác.

P0.2 còn drift nguồn 3D nhưng PR không thay bundle. Xem [SOURCE_PARITY.md](SOURCE_PARITY.md). Merge vào main có thể kích hoạt deploy; chưa merge khi đường phát hành và các gate áp dụng chưa rõ.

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

Không áp migration lên D1 đang phục vụ. Revert commit trong PR hoặc dùng deployment rollback; không reset/xóa tài nguyên đang chạy.
