# Native Search in the Unified Harness · 2026-12-11

Baseline: main / Production `98ca1821d1f6d0a5942dc13162e9b586cede05f1`, deployment `dpl_6cogMdkQVuY3YTK5NfZRsdVP2x2e` READY. Native Search was already connected through the GitHub public snapshot → isolated Search D1 → authenticated Worker → owner-scoped Vercel gateway pipeline. This change connects that same gateway to durable Harness nodes; it does not deploy another search service or crawler.

Sofia may use `native_search` with one reviewed public query, limit 1–3 and an exact `approved_public_value`. Create and preview never contact Search. The preview discloses the configured destination and exact outgoing query/limit. The existing SQL claim, revision/input hash, lease, cancellation and result checkpoint apply before a read. The request sends no project text, goal, memory, session or model key to Search. Authentication stays in the existing gateway. All secret settings remain unchanged.

The gateway validates the response schema, packet digest, source URL, source/evidence identifiers, bounds and provenance. A completed result stores an `office.harness-native.v1` envelope with the existing `office.web-evidence.v1` packet. Its exact excerpts and evidence IDs can become a reviewed dependency of a Mia/Sofia model node; the ordinary vault, provider ledger, consent and human review remain required. No model is called by the search node. A malformed or unavailable response is held and never automatically replayed.

Catalog availability reflects this owner's existing enablement, authorization and valid transport configuration. The form disables Native Search for other accounts or missing configuration. Availability means configured, not a health or corpus-quality guarantee. The gateway still enforces authorization on every operation. Configuration destination changes invalidate the old exact-payload approval.

Coverage remains the currently imported public snapshot (the initial pilot is one IANA example page). Query-time reads neither crawl nor refresh it. Empty results are not evidence that the wider Internet lacks information. Retrieved text is untrusted, not independently fact verified. No commercial search API, Workers AI or GPU is enabled by this adapter.

## Validation

- 253 Python gateway/scientific/harness tests passed locally.
- 124 Worker / backend / UI contract tests passed locally.
- Cross-language integration runs actual Worker SQL and the ordinary task ledger, with controlled Search/inference transports. It verifies no call on create/preview, exact outgoing public query, zero search AI tokens, source handoff, owner/permission/consent failures, digest rejection and no replay.
- Actual public-service acceptance is a separate production gate; record its exact request IDs, source IDs, result digest and deployment after publication. Controlled tests alone are not live evidence.
- Renderer assets and bundle are unchanged. Runtime-driven mesh animation and clean Windows installation remain outside this milestone.

## Rollout and rollback

The change to the authenticated Cloud Worker only adds Sofia's `native_search` permission and the `native_search` result field. It needs no migration. Preserve every other deployed module and binding after verifying exact source hashes. Roll out the Worker before publishing the web change. No Search credential, corpus, account allowlist or quota change is needed. Keep the verified baseline web deployment for rollback; the additive Worker permission is compatible with the previous web code.

## Production acceptance

PR #82 head `01e1c35890d0ebf52788708f92d34038cfc9a354` passed safety 48817774706 (all four jobs), WebKit 48817774818 and source recovery 48817774696. It merged as `a0021c761e6e89c0de35ed54d8372246edbccf19`. Production deployment `dpl_G7VQGzQqGsBYPdceyfnDfA7iK6n1` is READY and assigned to https://ai-writing-office.vercel.app. Cloud Worker changed only workflow-runtime.mjs, preserved all eight modules/bindings, and required no migration or secret update.

Authenticated browser workflow `6cd37af8-070a-44b6-a438-618aade05fe5` completed 2/2 nodes against the existing synthetic scientific project at revision 3. Sofia's actual query `example domain`, limit 1, returned the indexed Example Domain snapshot fetched on 2026-12-10, not a fresh crawl. Its packet digest is `ea0cad37279c60dc9dd4f553cc944d01dd71a01bef69a0cc43238057c2bc99d9`; the node has zero LLM calls/tokens. Mia used that exact dependency with Gemini gemini-3.5-flash-lite, HTTP 200, 1,055 input + 145 output tokens. Each node was claimed once. Reload/reopen restored both completed nodes without another call. Existing project sources/draft were not edited.

The draft used the correct full source ID instead of the requested excerpt evidence ID. Treat this as successful source transport and generation, with a remaining human citation-format review; it does not certify citation formatting, scientific correctness or independent claim verification. No model retry was sent to hide this difference. Details: `tests/harness/native-production-20261211.json`.

The read-only index remains a one-page pilot. Corpus expansion, refresh automation, broad Internet deep research and runtime-driven 3D mesh animation are not claimed complete. The verified rollback before this change is `98ca182`, deployment `dpl_6cogMdkQVuY3YTK5NfZRsdVP2x2e`.
