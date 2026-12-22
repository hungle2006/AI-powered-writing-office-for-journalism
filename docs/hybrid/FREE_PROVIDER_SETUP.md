# Cấu hình ba provider và nghiệm thu Atlas

Ngày kiểm tra tài liệu chính thức: 04/12/2026. Mốc mã nguồn: `b5a929b`. Đây là checklist chuẩn bị, chưa phê duyệt tài khoản hay gọi AI. Không sửa Vercel, Worker, D1 hoặc Production trong thay đổi này.

Mẫu [ai-provider-config.template.json](ai-provider-config.template.json) chứa tên biến chính xác, ba kết nối và cấu hình Atlas. Khóa, chủ sở hữu và thời hạn cố ý để trống; cờ bật AI, xác nhận miễn phí và đồng ý gửi dữ liệu đều tắt. Tệp mẫu không thể dùng làm bằng chứng API đã hoạt động.

## Đúng provider, model và tài khoản

| Provider trong ứng dụng | Model ứng viên trong mẫu | Điều phải xác minh trước khi phê duyệt |
| --- | --- | --- |
| `Google Gemini` | `gemini-2.5-flash-lite` | Project/tài khoản cụ thể ở Free Tier, model còn được cấp quyền và có giá Free Tier; đọc điều kiện sử dụng dữ liệu. Không liên kết billing hoặc nâng cấp tier. |
| `Groq` | `openai/gpt-oss-20b` | Organization cụ thể vẫn ở Free tier; model xuất hiện trong quyền truy cập và bảng hạn mức của organization. Không nâng cấp Developer hoặc thêm phương thức thanh toán. |
| `OpenRouter Free` | `openrouter/free` | Tài khoản/khóa đúng, còn hạn mức miễn phí và chấp nhận chính sách dữ liệu của model được chọn. Muốn cố định model thì dùng ID đang có biến thể `:free`; không dùng `openrouter/auto` hoặc danh sách fallback trả phí. |

Các ID trên là ứng viên dựa trên tài liệu công khai, chưa chứng minh quyền truy cập của tài khoản người dùng. Gemini mô tả free tier cho một số model và khác biệt sử dụng dữ liệu giữa free/paid. Groq công bố hạn mức theo organization; bảng hiện tại liệt kê GPT OSS trong Free Plan Limits. Các model Llama cũ đang được gắn Enterprise trên trang model nên không lấy chúng làm mặc định miễn phí.

`openrouter/free` chọn trong các model miễn phí hiện có; model thực tế có thể thay đổi. Để tái lập nghiên cứu, ưu tiên một ID `:free` còn hoạt động và ghi nhận model phục vụ thực tế khi nghiệm thu. Hạn mức có thể đổi theo tài khoản, không hardcode số dư từ tài liệu vào UI. Không mua credit để tăng giới hạn.

Nguồn: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Gemini billing](https://ai.google.dev/gemini-api/docs/billing), [Groq rate limits](https://console.groq.com/docs/rate-limits), [Groq billing](https://console.groq.com/docs/billing-faqs), [Groq models](https://console.groq.com/docs/models), [OpenRouter Free Router](https://openrouter.ai/docs/guides/routing/routers/free-router), [OpenRouter limits](https://openrouter.ai/docs/api_reference/limits).

## Checklist cấu hình server

1. Giữ `OFFICE_AI_ACCOUNT_ENABLED=0` khi chuẩn bị. Không đặt `OFFICE_AI_ACCESS_TOKEN`: đó là kênh operator `/api/ai-live`, hiện không có sổ D1 quota và thời hạn phê duyệt như kênh theo tài khoản. Nghiệm thu Atlas dùng Google session và POST `/api/cloud`.
2. Xác minh Google session thực tế, chủ sở hữu D1 và quyền của Worker trên môi trường biệt lập. Các kiểm tra dispatch/quota/device trên D1 dùng một lần không thay thế kiểm thử OAuth/HTTP đầu cuối. Không áp migration lên D1 đang hoạt động chỉ để làm UI báo sẵn sàng.
3. Lấy UUID người dùng từ phiên đã xác thực phía server để điền `OFFICE_AI_ACCOUNT_OWNERS`. Đây là owner của ứng dụng, khác với Google project, Groq organization và tài khoản OpenRouter. Giữ hồ sơ đối chiếu tài khoản/provider riêng tư; không đưa UUID thật hay thông tin tài khoản vào mẫu công khai.
4. Đặt ba khóa thật vào đúng biến bí mật server `OFFICE_AI_KEY_GEMINI`, `OFFICE_AI_KEY_GROQ`, `OFFICE_AI_KEY_OPENROUTER` trong phạm vi Preview được kiểm soát. Không dùng biến public/frontend, ô tên kết nối, localStorage hoặc GitHub. Không ghi khóa vào `approval_review`.
5. Sau khi xác minh từng tài khoản, cập nhật model ID nếu cần; đặt `free_confirmed=true` cho đúng kết nối và `approved_until` là Unix timestamp theo **giây**, kiểu số nguyên. Phải thỏa `now < approved_until <= now + 31*86400`; chọn thời gian ngắn cho lượt nghiệm thu. Không dùng mili giây, chuỗi ngày hay boolean. Ghi ngày kiểm tra, hạn mức, model, tài khoản và điều kiện dữ liệu vào hồ sơ riêng.
6. Serialize riêng mảng `connections_to_serialize_after_review` thành chuỗi JSON cho `OFFICE_AI_FREE_CONNECTIONS`. Toàn bộ tệp mẫu không phải giá trị biến này; `approval_review` chỉ là checklist, server không coi nó là cơ chế phê duyệt. Không đưa tên/model kết nối chưa xác minh vào allowlist hoạt động.
7. Chỉ bật cờ theo tài khoản ở môi trường nghiệm thu sau khi kiểm tra độc lập cấu hình và sổ quota. `ai_account_status` phải báo `ready`; đọc `remainingRequests`, `approvedConnectionCount`, `freeOnly` và hạn mức D1. `ready` không chứng minh khóa hoặc kết nối provider đã được kiểm tra.

## Một Agent, ba kiểm tra độc lập

Atlas hiện có một slot chính và một slot dự phòng. Có thể duyệt ba kết nối ở server, nhưng không có chuỗi fallback ba provider. Trước hết giữ `auto=false`, chọn lần lượt ba hàng sau làm primary và để fallback trống. Vai trò luôn là `atlas`, `mode=test`; chỉ gửi dữ liệu mẫu, với đồng ý gửi dữ liệu riêng cho từng yêu cầu.

| Lượt | Provider | Model ứng viên | Tên kết nối |
| --- | --- | --- | --- |
| 1 | Google Gemini | `gemini-2.5-flash-lite` | `gemini-atlas` |
| 2 | Groq | `openai/gpt-oss-20b` | `groq-atlas` |
| 3 | OpenRouter Free | `openrouter/free` hoặc ID `:free` đã duyệt | `openrouter-atlas` |

Mỗi yêu cầu dùng UUID `request_id` mới và được D1 giữ hai lượt thử ngay từ đầu. Với cap hiện tại 6 lượt giữ cho mỗi owner trong 24 giờ, ba yêu cầu đơn lẻ đã dùng toàn bộ ngân sách của owner; đừng tăng cap hay tạo tài khoản để lách giới hạn. Không gửi lại ID cũ sau lỗi không rõ kết quả. Ghi mã yêu cầu, trạng thái ledger, provider/model, kết quả đã khử dữ liệu riêng tư và thời gian; kiểm tra dashboard provider không phát sinh phí.

Yêu cầu test hiện giới hạn đầu ra 64 token; nhiệm vụ 700 token. Model reasoning có thể dùng hết ngân sách trước khi tạo câu trả lời. `finish_reason=length` phải vào kiểm tra thay vì coi là hoàn thành; nó không tự chứng minh khóa sai hay mạng hỏng. Không tăng ngân sách hoặc thử lại tự động để ép test đạt.

Sau ba lượt độc lập, kiểm tra fallback bằng fixture 429 có kiểm soát. Chỉ chuyển provider khi bị từ chối 429 rõ ràng; 503, timeout, kết quả thiếu và lỗi chưa xác định không được tự phát lại. Bản sửa đi kèm kiểm tra lại owner, phê duyệt, thời hạn và khóa ngay trước mỗi lần gọi, gồm lần dự phòng. Khi thay cấu hình/model/key hoặc hết thời hạn, phải phê duyệt lại; không tự gia hạn.

## Trạng thái và rollback

`account_disabled`, `connections_missing`, `free_approval_required`, `approval_expired`, `approval_invalid`, `credentials_missing`, `configuration_invalid`, `quota_unavailable`, `quota_exhausted` đều chưa cho phép chạy. Chỉ `ready` nghĩa là vượt các điều kiện cấu hình và quota ứng dụng hiện có. Nó chưa xác minh miễn phí theo số dư provider hoặc nghiệm thu 12 Agent.

Nếu cần dừng nghiệm thu, tắt cờ theo tài khoản và bỏ kết nối khỏi allowlist môi trường đó; không xóa ledger hoặc dữ liệu người dùng. Chỉ thu hồi khóa tại provider khi người sở hữu đã cho phép. Không promote Preview lên Production. Không coi mẫu/checklist hoặc fixture thành bằng chứng lượt AI thật đã thành công.

## Provider modes — production update
All nine fixed-host text adapters are present. For Production set `OFFICE_AI_EXTENDED_FREE_PROVIDERS=Cloudflare Workers AI,Z.ai` on both services, and `OFFICE_AI_EVAL_TEST_PROVIDERS=Cohere,SambaNova,NVIDIA NIM` with `OFFICE_AI_TEST_QUOTA_ENABLED=1`. The latter are for the owner's explicitly approved synthetic one-word connection tests only, never real prompts or workflow stages. An unverified provider is not presumed free. Mistral Free mode currently has no API inference entitlement (HTTP 402); leave Mistral locked unless an independently verified no-cost API entitlement is available. Existing preview-only evaluation flag remains separate. Never buy credits, add a payment method, or route silently to paid endpoints.
Sources: https://docs.z.ai/guides/overview/pricing ; https://developers.cloudflare.com/workers-ai/platform/pricing/ ; https://docs.sambanova.ai/docs/en/models/rate-limits and https://cloud.sambanova.ai/plans (conflicting free-tier descriptions; verify no-cost access first) ; https://docs.cohere.com/docs/rate-limits ; https://docs.mistral.ai/admin/billing-usage/usage-limits ; https://docs.nvidia.com/nim/large-language-models/get-started/index .
Use Z.ai only with glm-4.7-flash, glm-4.5-flash or glm-4.6v-flash. Workers AI account must have a verified Free plan or zero-cost hard limit (Paid Workers can charge above free allocation). Existing approval and encryption requirements remain; test with the provider dashboard and use only an account with no paid overage. All model IDs are user-supplied within fixed-host validation; actual model entitlements must be tested. No images, tool execution, embeddings, reranking or arbitrary API routes are enabled by this text integration. Existing task and test ledgers have no website count cap in Production.

## Đổi model, giữ khóa đã lưu
Trong cùng một nhân sự và cùng slot chính/dự phòng, giữ nguyên provider và để trống API Key khi đổi Model ID. Cloudflare Workers AI còn yêu cầu cùng Account ID. Nhập khóa mới khi thay provider, account Cloudflare, hoặc khi slot chưa có khóa. Xác nhận Free Only lại, lưu và kiểm tra kết nối mới; không suy ra quyền truy cập model từ khóa cũ. Máy chủ tái sử dụng khóa mã hóa trong đúng scope owner/role/slot, tăng revision và áp dụng thời hạn duyệt mới. Không sao chép khóa sang slot/nhân sự/tài khoản khác, không lưu khóa trong browser, không tự chạy inference. Các giới hạn và whitelist model vẫn giữ nguyên.

## Cohere compatibility adapter (2026-12-07)

Use the same encrypted primary/fallback slot and model-switch/key-reuse flow. Suggested text model for evaluation: `command-a-plus-05-2026` (or `command-a-03-2025` if authorized). The fixed compatibility endpoint sends developer instructions for tasks, disables thinking for the two documented reasoning model IDs to preserve the output budget, and reports HTTP 422/498 as parameter/authentication errors without exposing the upstream body. A task uses a bounded 40-second read timeout; a test uses 25 seconds. No automatic replay on ambiguous errors. These changes do not change the provider's approval policy: Trial keys are not permitted in commercial or production use; only explicitly approved synthetic probes may run in Production, and approved evaluation tasks require the existing Preview gates on both Vercel and Worker. Do not enable paid inference or assume an API key proves free entitlement. See https://docs.cohere.com/docs/compatibility-api and https://cohere.com/pricing .

## Cohere Command A+ cho nhiệm vụ thật

Mặc định Cohere vẫn chỉ kiểm tra mẫu. Chỉ kích hoạt `command-a-plus-05-2026`
trên Production sau khi chủ tài khoản xác nhận khóa được cấp quyền chạy tác vụ
thật và giới hạn chi phí phù hợp. Phản hồi thành công của probe hoặc API kiểm tra
khóa không chứng minh loại khóa. Không nhận khóa qua chat; thay khóa trong vault
bằng giao diện hiện có và kiểm tra grant cho cả khóa chính và dự phòng nếu dùng.
Xem [Going Live](https://docs.cohere.com/docs/going-live) và [Command A+](https://docs.cohere.com/docs/command-a-plus).

Trên Vercel **và** Worker Production: giữ danh sách provider có sẵn và bổ sung
`Cohere` trong `OFFICE_AI_EXTENDED_FREE_PROVIDERS`; đặt
`OFFICE_AI_COHERE_PRODUCTION_UNTIL` bằng Unix seconds trong tương lai, tối đa 31 ngày,
và `OFFICE_AI_COHERE_PRODUCTION_SLOTS` theo định dạng
`emma:<revision>:primary,luna:<revision>:primary` (thêm từng fallback đã xác minh,
nếu có). Không phê duyệt dự phòng chỉ vì khóa chính được chấp thuận.
Thay đổi vault làm đổi revision và yêu cầu xét lại. Không áp vào Preview.
Triển khai hai phía khi cờ còn tắt; sau phê duyệt mới bật và chạy một nhiệm vụ
không nhạy cảm có đồng ý riêng. Không cần probe trước khi chạy.
Rollback: bỏ mốc hết hạn ở một phía để ngừng gửi mới, giữ nguyên vault, bản nháp
và lịch sử. Không bật Evaluation Mode trong Production.

## Infrastructure boundaries in Harness

The **Hạ tầng Free Only** disclosure reads the existing authenticated Harness
catalogue. It is not a live health check, quota meter, start/stop control, or
permission to add instances. Opening it makes no provider request.

- Keep the existing Cloudflare Worker and D1 as the queue and checkpoint store.
  Browser Run now has an optional owner-only Cloud public arXiv metadata route
  (`arxiv-browser:1706.03762`). It is not connected to Harness, makes no AI calls,
  and never substitutes for the local reader. It is disabled unless both
  Vercel and the authenticated Cloudflare Worker set
  `OFFICE_BROWSER_RUN_ARXIV_ENABLED=1`, the Worker applies
  `migration-browser-run-arxiv.sql`, and Production stores the scoped
  `OFFICE_BROWSER_RUN_ARXIV_KEY` as a sensitive variable.
  Use only Browser Run Edit permission on the single Free account.
  Exact identifier consent, fixed arXiv HTTPS path, JavaScript disabled,
  single document request, current robots rules, minimum 15-second spacing,
  and a durable global cap of 20 attempts per UTC day apply. Only article
  title and identifier return; no text excerpt, retained content, or evidence
  claim. The arXiv robots rules are at https://arxiv.org/robots.txt.
  See [Workers Free Browser Run limits](https://developers.cloudflare.com/browser-run/limits/).
- Render Free serves the existing arXiv discovery route under exact query approval.
  For a sleeping Free instance, the owner-initiated opt-in first makes one
  tokenless `/healthz` readiness request. Only a ready response permits the
  approved discovery POST; no recurring wake, background keepalive, or retry.
  Do not duplicate it or keep it awake artificially. Availability in the catalogue
  means configured for this owner, not warmed up or guaranteed to have quota.
  See [Render's Free service limits](https://render.com/docs/free).
- Modal Jeeves is an independently gated decision advisor; it is not a Free Only
  browser fallback. A compute credit is not a guarantee of no charges.
  See [Modal budgets](https://modal.com/docs/guide/budgets).
- Northflank Free (256 MB) uses a separate lightweight receipt-coordinator
  image (`services/browser_worker/Dockerfile.coordinator`) when commissioned.
  It can validate the private Modal Worker 01 fixed offline layout receipt only;
  Chromium remains on Modal and queue/checkpoints remain on Cloudflare. Live
  browsing, customer data, automated dispatch, and any new paid resources stay
  disabled. The coordinator has a dedicated server-only key and is not yet a
  Harness route. See [the browser worker README](../../services/browser_worker/README.md).

## Fermyon receipt-only verification (owner Cloud workspace)

The optional Cloud scientific knowledge panel can preview and explicitly approve
receipt metadata before sending it to the fixed Fermyon Starter ranker. Only
revision-local source IDs, source SHA-256, evidence IDs, offsets, and relevance
scores leave Office; queries, titles, passages, drafts, and project IDs stay local.
Each execute binds the exact payload, destination, authenticated owner and saved
revision to the preview digest. The server compares the result against the local
canonical ordering and rejects mismatches. No model calls, storage or automatic
fallback; this does not change local retrieval or Harness scheduling.

Production configuration: `OFFICE_FERMYON_RANKING_ENDPOINT` must be the exact
approved `/rank-receipts` URL and `OFFICE_FERMYON_RANKING_KEY` is a dedicated
server-only sensitive key. Existing `OFFICE_INTELLIGENCE_OWNER_ID` restricts the
owner, and `OFFICE_SCIENTIFIC_ENABLED=1` is required. No key value is exposed to
browser or source. Remove the key to disable the optional control. The live pilot
and adapter were exercised only with invented test data; verification does not
establish scientific validity, source truth, or semantic relevance.
