# Bảng công việc V1.0 · 04/12/2026

Baseline GitHub `main` và [Production](https://ai-writing-office.vercel.app/) cùng ở `97d30d972434d86d1dc2ba230115b1b8d901b191`. Vercel `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg` READY. Mọi thay đổi của đợt này đi qua [PR #4](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/4). SHA và CI theo từng lần cập nhật PR.

```mermaid
flowchart TD
    P0["P0 Ổn định nguồn và CI"] --> P1["P1 Kết nối AI miễn phí"]
    P0 --> P3["P3 Cloud và phân quyền"]
    P3 --> P4["P4 Desktop và thiết bị"]
    P3 --> P1
    P1 --> P2["P2 Điều phối Agent"]
    P4 --> P5["P5 Bằng chứng và biên tập"]
    P2 --> P5
    P2 --> P6["P6 Trạng thái thật trên 3D"]
    P0 --> P7["P7 Hiệu năng và giao diện"]
    P3 --> P8["P8 Kiểm tra bảo mật"]
    P5 --> P9["P9 Nghiệm thu xuyên suốt"]
    P6 --> P9
    P7 --> P9
    P8 --> P9
```

| ID | Phụ thuộc | Trạng thái và bằng chứng | Tệp chính | Tiêu chí nghiệm thu còn lại |
| --- | --- | --- | --- | --- |
| P0.1 | — | Main và Production khớp SHA. 151 tài nguyên qua checksum. CI baseline lỗi assertion màu cũ, bản sửa `17ded8f` kiểm tra hồng/navy ngày đêm ở desktop/mobile | `desktop/test_real_3d_browser.mjs`, `.github/workflows/local-engine.yml` | Browser CI phải qua cả WebGL, bảng màu và điều hướng |
| P0.2 | P0.1 | Build authoring thành công. SHA256 `9bd64f05…` khác bundle Production `8b184f23…` | `web/studio-natural`, `web/vercel-office/public/app.mjs` | Tái tạo bundle và so sánh render, camera, nhân sự trước khi thay bundle |
| P1.1 | P0, P3 | Production `/api/ai-live` trả HTTP 200, `enabled:false`, `freeOnly:true`. Không có biến `OFFICE_AI_*` trong danh mục Vercel đã đọc. Adapter Gemini/Groq/OpenRouter có sẵn. PR thêm chẩn đoán cấu hình Free Only, sổ quota và quota còn lại | `web/vercel-office/live_ai.py`, `account_ai.py` | Tài khoản/model miễn phí được duyệt, cấu hình kín và chạy một Agent thật |
| P2.1 | P1, P3 | DAG cục bộ có checkpoint/lease/idempotency, phần chuẩn bị chạy trong kiểm thử. Thực thi Agent bên ngoài còn khóa | `services/local_engine`, `services/ai` | Workflow thật có chạy lại được, phân quyền, duyệt và lưu trạng thái |
| P3.1 | P0 | Gateway Google hiện có. Cả hai migration qua SQLite cục bộ, gồm chạy lại và giữ project cũ. D1 triển khai chưa có bảng ledger và thiết bị | `api/cloud.py`, `backend/cloudflare` | D1 biệt lập, Worker tương thích và kiểm thử OAuth với hai tài khoản |
| P4.1 | P3 | Bộ cài thử Windows x64 0.30.1 có Release, SHA256. Bộ đọc thư mục File API có PDF/DOCX/XLSX và văn bản | `desktop`, `desktop-release.json` | Cài/gỡ Windows sạch, native NTFS, thu hồi và đồng bộ có phép |
| P5.1 | P2, P4 | Evidence Pack có truy vết SHA và duyệt, xuất DOCX/Markdown/LaTeX/BibTeX và thêm HTML/CSV cục bộ trong PR | `services/local_engine` | Tìm nguồn trực tuyến thật, liên kết quy trình báo chí/khoa học/thí nghiệm và xuất PDF |
| P6.1 | P2 | Bộ kiểm thử kiểm tra 12 nhân vật, rig hữu hạn và render dừng/tiếp tục | `public/office-bootstrap.mjs`, `public/app.mjs` | Dùng sự kiện tác vụ thật cho trạng thái, thông tin nhân sự và chỉ số |
| P7.1 | P0 | Lazy load 3D, worker giải nén và truy vấn dữ liệu, giữ thời gian dừng của giọt nước | `public/runtime-performance.mjs`, `desktop/test_performance_browser.mjs` | Profiling trên thiết bị thật, p75 INP/LCP/CLS và nghiệm thu cảm ứng |
| P8.1 | P1, P3, P4 | Có kiểm thử phòng thủ cho phiên, origin, quota, đường dẫn cục bộ và replay | `backend/cloudflare/*test*`, `web/vercel-office/test_*.py` | Đo và kiểm chứng cách ly hai tài khoản và thao tác có duyệt trên môi trường biệt lập |
| P9.1 | P1–P8 | Chưa đạt. 149 Python test gồm 9 ca chẩn đoán AI và 5 ca xuất HTML/CSV mới, 22 Node test, 20 assertion evidence/retrieval | `.github/workflows`, `docs/hybrid/QA_CHECKLIST.md` | Đăng nhập → Evidence Pack → Agent thật → bản thảo → duyệt → xuất → đồng bộ → thu hồi |

Rollback mỗi thay đổi trong PR bằng cách revert commit tương ứng. Bản rollback Vercel đang phục vụ là `dpl_E85yDcsPFj8sZ84BGGP3FuLAKBxg`. Migration chỉ mới chạy trong SQLite tạm ở đợt này.
