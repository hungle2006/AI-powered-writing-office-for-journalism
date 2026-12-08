# Atlas AI Cloud V1 — Second account, private operator

Phase 1 isolates inference from the primary application. Primary remains authoritative for users, Google sessions, vault, tasks and drafts; Vercel's Production OAuth already permits only the verified operator email. No separate sign-in or account replication on Second. Second never receives a Google cookie, user email, API vault key, or entire document. Only a bounded explicitly approved goal, verified owner UUID and request UUID may be sent by the future Vercel bridge.

## Deployment/activation
- Deploy worker.mjs as an ES module to the Second account with native AI and D1 DB bindings. Apply schema.sql only to a new isolated database. No public application or CORS; public health, if a route is eventually enabled, reveals only install status.
- Default ATLAS_ENABLED=0; do not publish a route or call inference until operator verifies Workers Free plan, confirms data permission, and configures a unique 32-byte secret in both runtimes, verified operator UUID, ATLAS_FREE_CONFIRMED=1 and ATLAS_APPROVED_UNTIL (Unix timestamp within 31 days). No paid plan, no billing changes, no auto-fallback between accounts. A 20 attempts/day application cap is not a monetary cap. Provider free quota remains authoritative; stop on failure.
- Vercel bridge must use Primary's authenticated status including verified exact email, never a user-supplied owner/email. Sign raw JSON with HMAC-SHA256 over atlas.v1 + LF + POST + LF + /v1/decide + LF + timestamp + LF + body. Headers X-Atlas-Timestamp and X-Atlas-Signature. Request JSON exact keys owner_id, request_id, consent, goal. HTTPS only, no redirects; per-click consent and durable request ID. Worker validates signature, time window, UUID, consent, fixed schema, cap and deduplication. Never auto-retry ambiguous outcomes.
- Keep all user-facing integration disabled until a real authorized end-to-end test and an unauthorized-account rejection test. No real data used for initial acceptance.
- Worker logs no goal or AI output; D1 stores only request ID, day, time, status. Review retention before enabling. No external raw output or automatic task execution.
- Next: Vercel bridge, explicit UI suggestion, Vietnamese evaluation set; then semantic memory with consent + owner isolation; evidence retrieval with source URLs and human review. Vectorize/R2/Modal not required for phase 1.

Official references: https://developers.cloudflare.com/workers-ai/models/clef-flash/ ; https://developers.cloudflare.com/workers-ai/concepts/decision-models/ ; https://developers.cloudflare.com/workers-ai/platform/pricing/ ; https://developers.cloudflare.com/workers/configuration/secrets/ .

## Vercel bridge implementation

The existing authenticated account decision endpoint now offers `clef` as a distinct advisory engine. Only a verified Primary session with the exact permitted email and matching owner UUID can use it. Separate explicit consent, strict HTTPS worker hostname, HMAC signature, single outbound call, bounded response, closed preset validation and confidence floor. No automatic provider or account switching. It does not consume agent-task quota; Second enforces its dedicated durable 20/day attempt cap.

Server-only activation variables (Production only): OFFICE_ATLAS_ENABLED=1, OFFICE_ATLAS_FREE_CONFIRMED=1, OFFICE_ATLAS_OWNER_ID (same UUID as Worker), OFFICE_ATLAS_ENDPOINT (exact atlas-ai-cloud.<registered-subdomain>.workers.dev/v1/decide HTTPS URL), OFFICE_ATLAS_SIGNING_KEY (unique 64 hex chars, shared via secure environment secret), OFFICE_ATLAS_APPROVED_UNTIL (same expiry, <=31 days). Do not place secrets in source or chat. Second's workers.dev subdomain was not registered as of 2026-12-08; no route or inference enabled. Billing plan read was denied on the previous inspection; operator must verify Free plan, no automatic overage, and approve actual data transmission. Preview can exercise fixtures only, not Production Second. Use a separate isolated worker for real preview acceptance if needed.

Disable either side's enable flag to stop inference. No database changes to Primary. No copy of keys or user records. UI displays configuration readiness, not a verified live inference claim. Local rules remain available without network AI.

## Phase 2 candidate: bounded private extensions

Worker-side modules use the same signed request envelope, timestamp and exact request path (instead of hard-coded /v1/decide). All mutation/inference/search operations use the existing shared 20-attempt/day ledger. No arbitrary model or URL fetch. The original Vercel bridge only exposes workflow choice; the new paths are not exposed in the production web app. Keep ATLAS_ENABLED=0 and ATLAS_MEMORY_ENABLED=0 until explicit owner authorization, verified free entitlement, and live isolated acceptance. Never copy personal documents automatically.

- /v1/evidence/evaluate: claim + excerpt, advisory support classification, not external fact verification.
- /v1/quality/evaluate: goal + draft, quality and possible evidence gaps (not proof).
- /v1/router: goal + 2–5 allowed provider names; suggestion only, does not verify a provider's free status or authorize it.
- /v1/research/rank: query + up to 6 supplied source objects, lexical ranking only; no internet retrieval or source verification.
- /v1/memory/add, /search, /list, /forget: explicit notes only; private owner namespace, BGE-M3 dense 1024D vectors, D1 active record controls visibility, 100-note maximum, no automatic retention/import. Apply memory.sql and bind MEMORY to atlas-private-memory. Empty index exists, but do not store or query until authorized. Async Vectorize mutations are queued, not proof of completion. D1 backup retention may retain historical deleted data; review provider retention before enabling. If a partial write is uncertain, keep pending row and allow explicit forget; no automatic replay. Disable inference after approval expires; dashboard operator cleanup must remain available if service is disabled. No user-facing integration until deletion and live model schema accepted.
- /v1/usage: ledger attempts, not monetary billing. 
- benchmark-vi.json and score-benchmark.mjs: 18 manually authored Vietnamese examples; preliminary, not representative, no actual benchmark scores yet. `node backend/ai-cloud/score-benchmark.mjs predictions.json` scores manually collected predictions offline. Expand and adjudicate before setting confidence threshold.

Resources prepared: account Second has an empty 1024D cosine Vectorize index and a registered workers.dev route. The deployed v1 worker remains disabled. Never publish shared key in GitHub or chat; configure via Cloudflare and Vercel dashboards. 

### Privacy acceptance guard

Forget must not race a still-reserved original note write. Pending notes may be forgotten after their originating ledger row is terminal. Ambiguous reserved rows require operator investigation before cleanup. Deletion requests use duplicate protection but are not blocked by the 20-attempt daily AI cap; they can themselves contribute to the ledger's daily count. The count is a conservative operation-attempt total, not verified AI usage. Before exposing memory to the owner, verify Vectorize mutation completion, deletion under disabled inference, and recovery of pending records; do not promise physical erasure based only on queued acknowledgement. 

### Activation checklist (operator dashboard only)

1. Confirm Workers Free in the Second account. Do not upgrade or add a paid billing method merely to enable this service. Verify model pricing/limits and free cutoff; no overage or account rotation.
2. In a trusted local environment generate a fresh 32-byte random secret encoded as 64 lowercase hexadecimal characters. Enter it directly as Cloudflare Worker secret ATLAS_SIGNING_KEY and Vercel Production sensitive variable OFFICE_ATLAS_SIGNING_KEY. Never paste it into chat, issue, repo, browser code, or logs.
3. Set ATLAS_OWNER_ID and OFFICE_ATLAS_OWNER_ID from the exact authenticated Production Google owner's Primary UUID (never a user-entered email or a preview account ID). The UUID is configuration, not an authentication credential. Set matching future approval timestamps <=31 days only after free eligibility and consent. Keep ATLAS_ENABLED and OFFICE_ATLAS_ENABLED at 0 until verified.
4. Confirm unauthorized and wrong-owner requests fail; run one explicitly approved synthetic Vietnamese task, confirm exactly one ledger record and no repeat call; verify Primary's current verified owner, ensure route only accepts authenticated requests, inspect usage; then enable for the personal user only. Real user data requires explicit per-operation consent.
5. Phase 2 requires its own acceptance: apply memory.sql, bind MEMORY, verify embedding schema and exact dimensions, verify queue visibility and deletion using synthetic notes, then provide user-facing store/list/search/forget controls. Keep ATLAS_MEMORY_ENABLED=0 until these are complete. 
