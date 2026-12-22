# Fermyon lightweight receipt ranking

The former full Python WASM pilot built locally but repeatedly returned HTTP 500
on Fermyon Cloud. The official static component passed on the same account, so
this smaller compatible Spin module uses JavaScript WASM (2.3 MB). It validates
canonical receipt identity hashes and orders precomputed relevance scores, not
full-text ranking, source verification or semantic relevance. No project text,
queries, documents, network egress, AI, or storage are used. The canonical Office
retrieval stays local and unchanged. Do not reroute Harness automatically.

POST `/rank-receipts` accepts `office.evidence.rank-receipts.v1` with a bounded
array of canonical metadata candidates. An independently held 384-bit random
bearer key is required; only its SHA-256 verifier is compiled. Never send the key
to the build or commit the generated verifier, module, or bundle. Key rotation
requires redeployment using a new verifier. The key belongs in a server secret store.

Reproduce with Spin 4.2.1, js2wasm 0.6.1, project-pinned esbuild 0.25.12 and
`FERMYON_RANKING_KEY_SHA256` input to `spin build`. Run `node --test rank.test.mjs`.
On 2026-12-22 deployment v0.3.0 passed live HTTP smoke 200/401/200/400 on synthetic
metadata, exact ordering verified. It replaces the standalone pilot only.
