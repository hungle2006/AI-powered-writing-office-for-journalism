# Release gate — chưa đạt

- [x] Nhánh riêng, base SHA, baseline/rollback được ghi nhận.
- [x] Kiểm tra local source/build/regression cho checkpoint.
- [x] Không bật AI, migration, trả phí hoặc promote Production.
- [ ] Đối chiếu đầy đủ nguồn Production và Cloud Google/HMAC/OIDC.
- [x] GitHub CI tại code commit 2b30052 thành công; cập nhật tài liệu sau đó không thay đổi mã ứng dụng.
- [ ] Preview từ nguồn commit mới build và kiểm tra HTTP/browser.
- [ ] Isolated deployed OAuth, owner isolation, quota/device migration acceptance.
- [ ] Provider account Free Only đã duyệt, secret an toàn, inference thật có consent.
- [ ] Một workflow đầu vào → draft → kiểm chứng → duyệt → xuất tài liệu chạy thật.
- [ ] Durable live DAG/resume và device task/evidence sync.
- [ ] Nghiệp vụ journalism/science, nguồn thật, PDF và các định dạng đầu ra nghiệm thu.
- [ ] Windows dependency lock, signing, clean install/uninstall/native permission tests.
- [ ] 3D/browser/performance/security và rollback diễn tập.
- [ ] Người dùng chấp thuận phát hành sau nghiệm thu.

Không promote Production bằng nhánh checkpoint này. Revert commit trong PR hoặc dùng nhánh rollback; không reset hay xóa tài nguyên đang chạy.
