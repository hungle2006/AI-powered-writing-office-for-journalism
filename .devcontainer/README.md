# GitHub Codespaces · môi trường phát triển

Môi trường Linux gồm Python 3.12, Node.js 24, các phụ thuộc Python trong venv
và npm theo lockfile. Post-create cài đặt một lần; nếu cập nhật phụ thuộc, chạy
`bash .devcontainer/bootstrap.sh` hoặc Rebuild Container.

1. Mở [Codespaces](https://github.com/codespaces/new), chọn repo AI Writing Office,
   nhánh cần phát triển và máy 2-core nếu khả dụng. Kiểm tra hạn mức miễn phí
   và ngưỡng chi trả $0 trước khi khởi tạo.
2. Đợi post-create hoàn tất. Tại terminal:

   ```sh
   source .venv/bin/activate
   bash .devcontainer/smoke.sh
   npm run dev
   ```

3. Trong tab Ports, mở cổng **8765** ở chế độ Private; dùng đường dẫn
   `/start.html` hoặc `/index.html`. Đây là bản xem trước local, không phải
   Vercel Production. Dừng server bằng Ctrl+C và stop Codespace khi không dùng.

Smoke test kiểm tra manifest, Graphify web, source package, npm tests và luồng
biên tập 12 bước xác định với dữ liệu giả lập. Không gọi AI thật, không chạy GPU,
không đổi Cloudflare/Vercel, không đưa secrets lên Codespaces, không mở cổng
công khai. Các API Cloud/Google OAuth và bộ cài Windows vẫn kiểm thử ở luồng
riêng; Codespaces không thay thế máy chủ Production hoặc Windows desktop.

Graphify CLI là tùy chọn phát triển, cài trong venv riêng theo
[GRAPHIFY.md](../docs/hybrid/GRAPHIFY.md).

Codespaces tính cả tài nguyên lưu trữ khi dừng. Giữ máy nhỏ, dừng khi không
cần và chỉ xóa khi đã commit/push toàn bộ công việc cần lưu.
