# Fermyon evidence-ranking pilot

Spin WASM component using the Office canonical passage-retrieval algorithm, copied
from `web/vercel-office/scientific_knowledge.py` at build time rather than forked.
No outbound hosts, database, storage, provider, model calls, or input logging.
This is a standalone pilot, not connected to the authenticated Harness. Its public
health endpoint exposes no project data; POST `/rank` requires a dedicated 384-bit random bearer key. Only its
SHA-256 verifier is compiled into the component, never the key itself. The default Office workflow stays local.
Do not send real project sources without per-request explicit destination consent.

Install Spin (verified official release), use the pinned build requirements in a
virtual environment. Generate a dedicated 384-bit random key in a server secret
store and pass only its SHA-256 digest as `FERMYON_RANKING_KEY_SHA256` during
`spin build`. Deploy only to an approved Starter plan. Rotate by rebuilding with
a fresh verifier. Never commit the bearer key or expose it in URLs or logs.

`POST /rank` accepts JSON `{ "schema":"office.evidence.worker.v1", "query":"tree canopy increased", "sources":[{"source_id":"s1","title":"Tree canopy","text":"Tree canopy increased by 5 percent."}] }`.
Results contain canonical evidence IDs, exact offsets and source hashes; no AI or
claims of semantic verification. Input bounds: 96 KB, 20 sources max, 180 query chars.
The private pilot builds and passes the local HTTP smoke; on 2026-12-22 the
Fermyon deployment reported ready but its public endpoint returned HTTP 500.
Do not enable routing to it until the live smoke succeeds.

Typical local smoke: `/health` 200, unauthenticated `/rank` 401, authorized sample
`/rank` 200 with canonical receipts, malformed sample 400.

## Live compatible receipt helper

The deployed Fermyon runtime now uses the [receipt-only JS/WASM component](receipt_wasm/README.md).
Its live smoke tests passed. Full canonical retrieval still executes locally; the
Python full-text WASM adapter above remains an offline candidate, not deployed.
