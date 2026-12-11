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
