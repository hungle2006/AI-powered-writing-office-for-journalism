# P1 Unified Harness · 2026-12-10

P1 runtime/registry/context/memory/scheduling/gateway/algorithm-first code is implemented for explicit user-driven batches. Verify production and browser acceptance; remote Native Search, runtime-controlled mesh animations, and clean Windows install remain pending. Details: [P1 Harness acceptance](P1_HARNESS_ACCEPTANCE.md).

---

# Lộ trình ưu tiên

| Mức | Hạng mục | Trạng thái |
| --- | --- | --- |
| P0 | Đối chiếu nhánh, deployment, bindings, D1 và Windows artifacts | Đã kiểm tra đọc; parity chưa đạt |
| P0 | Build offline, loại private outputs khỏi package, CI trên nhánh làm việc/PR | Đã triển khai và kiểm thử local |
| P1 | Router Free Only, lỗi không replay, account route trong nguồn Git | Có mã và tests; chưa live |
| P1 | Khôi phục/đối chiếu Cloud HMAC/Google Production với nguồn OIDC | Bị chặn parity; giữ nguyên Production |
| P1 | Tài khoản provider miễn phí được duyệt, secret phía server, expiry/quota | Chưa cấu hình; không tự bật dịch vụ |
| P2 | D1 quota/device migrations trong môi trường biệt lập; login E2E | Chưa triển khai remote |
| P2 | Một agent thật: bằng chứng được phép gửi → draft → kiểm chứng → duyệt | Chưa chạy; cần P1 và P2 auth/quota |
| P3 | DAG bền vững dùng cùng pipeline account AI, resume và progress thật | Local primitives có; executor live chưa có |
| P4 | Task/evidence sync, offline conflicts, NTFS native grants | Chưa triển khai |
| P4 | Dependency locks, signing, cài/gỡ Windows sạch | Chưa nghiệm thu |
| P5 | Journalism/science thực, nguồn Internet xác minh, PDF export | Chưa hoàn thiện |
| P5 | DOCX/Markdown/LaTeX/BibTeX ghi chú bằng chứng cục bộ đã duyệt | Có mã và tests, chưa UI |
| P6 | 3D phản ánh trạng thái live; browser/performance acceptance | Tài nguyên giữ nguyên; chưa live |
| P7 | Release/rollback có bằng chứng, phê duyệt promote | Chưa đạt |

Không coi local fixtures, build thành công hoặc số lượng agent khai báo là bằng chứng hoàn tất luồng nghiệp vụ.
