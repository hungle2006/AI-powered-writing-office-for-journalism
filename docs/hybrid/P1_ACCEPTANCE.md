## Unified Harness acceptance

Run one Sofia evidence workflow before enabling new tools for every role. Exact consent, no replay and durable reopen are separate from human claim-to-excerpt review. See [Unified Agent Harness](UNIFIED_AGENT_HARNESS.md).

# P1.1 v2 — đã phát hành, nghiệm thu lõi thành công

Production `0e23e2b` đã READY. Đã xác minh Google login; Local/Clef phân loại và chọn nhân sự; liên kết quyết định → Emma/Cohere; bản nháp và lịch sử sau reload; cổng duyệt buộc xác nhận rồi Áp dụng. Mẫu dịch sau PR #66 đã trả tiếng Anh. Phân tích sâu Atlas bị provider Gemini trả HTTP 503 (`provider_unavailable`), kết thúc review và không tự gửi lại; chưa chứng nhận thành công engine này. Jev trả phí và Modal GPU chưa kích hoạt. Bản nháp vẫn cần duyệt chất lượng.

108 mẫu Clef native và 26 kiểm tra D1 biệt lập là các bộ bằng chứng riêng, không thay thế nghiệm thu ứng dụng. Chi tiết: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md), [P11_AUTHENTICATED_ACCEPTANCE.json](P11_AUTHENTICATED_ACCEPTANCE.json), [P11_RELEASE_CHECKPOINT.json](P11_RELEASE_CHECKPOINT.json).

Bằng chứng v1 được giữ tại [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); checkpoint v2 ở trên là trạng thái hiện hành.

# P1 · Dual Intelligence — kiểm tra ngày 09/12/2026

Đối chiếu theo **Master Prompt V1.0 Official**; đánh số bên dưới theo Master Prompt, không theo bảng lịch sử. Checkpoint Production đã xác minh: `497a693` (PR #46). Hai lượt Free Only riêng biệt trên cùng bản đều lưu đủ 12 bản nháp sau reload. Mỗi lượt dùng mục tiêu thư viện giả lập và gọi model thật; đây là bằng chứng về vận hành, không phải kiểm chứng nguồn hoặc chất lượng nghiên cứu.

| Mục | Trạng thái | Bằng chứng và phần còn thiếu |
|---|---|---|
| P1.1 · Router | Một phần | Local/Clef/Modal dùng các hành động riêng, không đồng thời và không âm thầm dùng GPU. Local có kiểm thử; cần nghiệm thu live Clef và Jeeves chỉ khi đủ quyền và ngân sách. |
| P1.2 · Token | Một phần | Candidate: ngân sách đầu ra theo 12 vai trò cho yêu cầu ngắn tường minh; không đổi payload văn bản, ngưỡng probe hoặc luồng có nguồn, ngữ cảnh bàn giao và model suy luận. Có test payload và analytics usage hiện hữu; chưa đo token tiết kiệm hoặc chất lượng trên bộ mẫu live. |
| P1.3 · Điều phối | Tuần tự đã nghiệm thu | 12/12 Free Only hai lượt; có checkpoint, duyệt đầu vào từng bước, giữ sau reload, không replay tự động. Chưa tích hợp DAG song song, bộ nhớ theo vai trò hoặc tiếp tục nền nhiều thiết bị. |
| P1.4 · Bộ nhớ | Một phần cục bộ | Có phạm vi, lưu có phép và retention trong thư viện local; chưa có BGE-M3/Vectorize chạy thật hay nghiệm thu xóa/cách ly trên Cloud. |
| P1.5 · Bằng chứng | Một phần | Candidate: đối chiếu mã trích dẫn trong bản nháp với mục đã chọn của Evidence Pack ngay tại trình duyệt, có dòng và vị trí nguồn; không biến kết quả khớp mã thành xác minh thực tế. Chưa tự xác minh DOI, mâu thuẫn và xếp hạng semantic. |
| P1.6 · Chất lượng | Một phần | Điểm kiểm tra trích dẫn hỗ trợ duyệt thủ công. Chưa đánh giá độc lập độ đúng, logic, chất lượng báo chí/khoa học trên bộ tiếng Việt. |
| P1.7 · Nghiên cứu | Một phần | Có tìm Crossref/PubMed có duyệt ở local và đường xuất Evidence Pack; chưa nghiệm thu nối nguồn thật vào Agent web, tổng quan học thuật và các định dạng đầu ra trên cùng một luồng web. |

## Cổng phát hành candidate

- Chạy Safety CI và Mobile WebKit cùng đúng SHA. Giao diện Evidence Review giữ CSP `connect-src 'none'`; không thêm gọi mạng, lưu Cloud hay model trả phí.
- Quick/standard/evidence/long/thinking là trường hợp kiểm thử ngân sách. Khác biệt mức trần không phải lượng token thực chạy; chưa tuyên bố mức tiết kiệm.
- Không áp migration, không bật GPU và không gộp nguyên PR #32 chưa được rebase. Cần kế hoạch nghiệm thu riêng cho Cloud Memory và nguồn nghiên cứu thật.

Native Search/Deep Research: require bounded live HTTPS retrieval, durable reopen, original excerpt offsets and honest verification labels. A one-page smoke is necessary but insufficient for multi-source, multi-round Research or product release. See [Native Search](NATIVE_SEARCH_ENGINE.md) for the acceptance command and outstanding gates.
