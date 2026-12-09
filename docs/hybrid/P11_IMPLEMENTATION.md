# P1.1 Intelligent Decision Engine — 09/12/2026

Baseline đã xác minh: main `e642551`, Production `dpl_7RV7zfmkiTxiBPXiN2mjbqyADj4r`. Branche `work/p11-decision-engine-20261209`. Tài liệu mô tả candidate, chưa phải chứng nhận V1.0 Official.

## Kiến trúc đã triển khai

- `decision_engine.py` giữ duy nhất entrypoint có xác thực qua account gateway. Các adapter Local/Clef/Jev/Modal giữ nguyên quyền, endpoint, consent, ledger và quota hiện hành. Không thêm router LLM gọi ẩn.
- `decision_intelligence.py` bổ sung phân tích Việt–Anh theo quy tắc minh bạch: 10 nhóm nhiệm vụ, nhiều lĩnh vực, độ phức tạp 1–5, yếu tố bằng chứng/rủi ro/suy luận/khối lượng, gợi ý nhân sự theo `live_ai.ROLE_INSTRUCTIONS`. Đây chưa phải bộ phân loại ngữ nghĩa được huấn luyện.
- Local chọn đội hình theo yêu cầu thay vì preset cố định; bản dịch đơn giản chỉ Atlas và Emma. Atlas vẫn là bước bắt buộc của orchestrator hiện hành. Lead và support được tách rõ; không gọi tất cả 12 người mặc định.
- Router chỉ đề xuất primary đã được chủ sở hữu cấu hình, kiểm tra revision, expiry, policy và capability intersection web/Worker. Fallback đã cấu hình chỉ có thể chạy theo chính sách HTTP 429 hiện hữu. Không thay model/khóa hoặc ưu tiên năng lực model chưa đo.
- Kế hoạch có thứ tự phụ thuộc, chuyên môn, công cụ cần phê duyệt riêng, mức trần token từ Adaptive Token Policy, tiêu chí hoàn tất và kiểm tra quota ứng dụng. Backend hiện hành tiếp tục kiểm tra lại revision/quyền/quota trước mỗi lần thực thi.
- Confidence được ghi rõ heuristic/provider-reported, `calibrated=false`; ngưỡng `OFFICE_DECISION_CONFIDENCE_THRESHOLD` mặc định .75, chỉ nhận .5–.99. Mơ hồ, nghi injection hoặc phản hồi review cần duyệt; có thể yêu cầu gợi ý nội bộ, không tự gọi thêm model.
- Decision Center có ý định, độ khó, lead, nguồn/model, confidence, latency, kết nối từng bước, hạn mức và nhật ký 20 mục trong phiên. Chỉ dùng textContent. Đổi mục tiêu ẩn đề xuất cũ; đổi tài khoản xóa nhật ký. Không lưu mục tiêu/cache/secrets trong trình duyệt hoặc bộ nhớ dùng chung server.
- Phân tích có vòng đời đề xuất; trạng thái chạy/kết thúc vẫn lấy từ workflow ledger hiện hành. Không tạo nguồn trạng thái thực thi thứ hai. Cảnh báo chờ mềm không abort hoặc replay request quyết định. Timeout transport trong adapter và giới hạn 180 giây của nền tảng là giới hạn kỹ thuật riêng.
- `task_allowed:false` được giữ qua projection kho khóa và áp dụng đồng nhất phía backend, kể cả provider khác Cohere.

## Nghiên cứu và quyết định áp dụng

Đã đọc nguồn chính thức ngày 09/12/2026:

- [Cloudflare Clef-Flash](https://developers.cloudflare.com/ai/models/@cf/cloudflare/clef-flash/): dùng model ID chính thức hiện có, System One và các dạng Choice/Score/Noul. Tên trong yêu cầu “Noul” đúng, không tự đổi sang dạng API khác.
- [Clef-Omni](https://developers.cloudflare.com/ai/models/@cf/cloudflare/clef-omni/): khả năng media là model riêng; pipeline hiện tại chỉ gửi text, không thêm upload/media hoặc kích hoạt model mới.
- [TypeSafe Quickstart](https://docs.typesafe.ai/introduction/quickstart): `jev-latest`, `POST /v1/systemone`, câu hỏi có schema. Giữ adapter đã kiểm thử, không suy diễn giá/quota tài khoản từ marketing. Bỏ giá hardcode chưa xác minh trong consent UI.
- [RouteLLM](https://arxiv.org/abs/2406.18665): routing cần dữ liệu đánh giá chất lượng/chi phí. Không tự gán điểm năng lực cho model khi chưa có số liệu của dự án.
- [On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599): score và độ đúng thực tế khác nhau. Báo cáo ECE chỉ chẩn đoán trên bộ synthetic, không gọi là confidence đã hiệu chỉnh.

## Kiểm thử và giới hạn nghiệm thu

`tests/decision/requests.json`: 100 đề bài synthetic Việt–Anh (10 nhóm × 10), viết trước khi chạy benchmark; `scripts/benchmark_decisions.py` xuất `P11_BENCHMARK.json`. Local đạt 100/100 intent, lead, topology trên bộ này. Đây không phải độ chính xác ngoài thực tế, không so sánh thắng model khác. Các ca policy, quota, mơ hồ, injection, HTTP 403/429/503, no-replay và secret projection nằm trong test Python; UI có ca XSS text, xóa gợi ý cũ và không tự thực thi.

Chưa nghiệm thu live Clef/Jev/Modal/LLM Router trên cùng dataset; không kích GPU/API trả phí. Model version cụ thể, context window, tốc độ, quota provider và chất lượng tiếng Việt chưa được provider trả về đáng tin cậy nên giữ `null`/`not_verified`. Không tuyên bố routing tối ưu, tiết kiệm token, confidence hiệu chỉnh hoặc P1.1 hoàn tất toàn bộ.

## Tiếp theo và rollback

Nghiệm thu Local trên phiên Google thật, Preview và Production theo đúng SHA. Sau đó thu dataset độc lập có nhãn chuyên gia, số liệu model/usage thật có consent để hiệu chỉnh confidence và so sánh routing. Chỉ thêm cache khi có lợi ích đo được và đủ fingerprint owner/project/config/model; hiện không cache để tránh stale/cross-owner reuse.

Không đổi schema D1, migration, Worker, OAuth, Desktop hoặc bundle 3D. Rollback bằng revert commit của PR; không xóa dữ liệu hay deployment rollback trước đó.

Kiểm tra local: 182 Python tests tại web/vercel-office và 73 Node tests giao diện đều PASS; manifest/build/recovery xác minh 157 public assets. Không có phiên Google trong trình duyệt kiểm thử hiện tại; chưa nghiệm thu API có xác thực.

Đã đồng bộ main `616c99e` (PR #53) và giữ bản sửa lịch sử nhiệm vụ. PR #55. Bổ sung nghiệm thu Decision Center trong Mobile WebKit tại 320/390/844/1440 px: đọc proposal fixture, kiểm tra bước/lead/nhật ký, chống tràn và vô hiệu hóa khi đổi mục tiêu. Fixture không gọi provider thật.
