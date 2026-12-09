# P1.1 v2 — code đã hợp nhất, chờ nghiệm thu phiên thật

Nguồn chuẩn và rollout: [P11_V2_IMPLEMENTATION.md](P11_V2_IMPLEMENTATION.md). Đã có 108 phản hồi Clef thật và 26 kiểm tra D1 biệt lập; chưa coi đó là nghiệm thu qua phiên Google hoặc Production. Bộ 100 câu đơn giản của v1 là bằng chứng lịch sử, không chứng minh độ chính xác ngữ nghĩa. PR #60 đã hợp nhất thành `5de0fe5`; cả ba luồng CI của candidate `312fc9e` thành công. Worker Second/Primary đã triển khai và xác minh checksum; D1 quick_check=ok. Production `5de0fe5` đã READY trên tên miền chính; bốn CI trên main đều thành công và tệp HTML/JS/CSS phục vụ khớp nguồn phát hành. Chưa chứng nhận luồng sau đăng nhập vì còn chờ Google xác minh thiết bị.

# Historical checkpoint: P1.1 v1 candidate (superseded by v2 above)

Triển khai trên `work/p11-decision-engine-20261209` từ `e642551`. Chi tiết module, bằng chứng và giới hạn: [P11_IMPLEMENTATION.md](P11_IMPLEMENTATION.md); benchmark synthetic 100 đề bài: [P11_BENCHMARK.json](P11_BENCHMARK.json). Chưa đánh dấu hoàn tất P1.1: cần CI/Preview/Production theo SHA mới, nghiệm thu phiên thật và so sánh model live nếu đủ điều kiện. Không đổi Worker/D1/OAuth hoặc bật GPU.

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
