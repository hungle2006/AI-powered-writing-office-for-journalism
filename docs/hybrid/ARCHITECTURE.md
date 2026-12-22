# Web runtime source map

`web/vercel-office` remains the Vercel deployment root. Start here when tracing a request:

| Public entry point | Internal responsibility |
| --- | --- |
| `api/cloud.py` | Same-origin route, session cookies, Worker transport and dispatch. `cloud_request.py` validates JSON bodies; `cloud_oauth.py` handles Google OAuth host policy and exchange. |
| `harness_runtime.py` | Harness actions and common owner/consent gates. `harness_step.py` owns single-step preview, exact approval and execution; `harness_batch.py` runs batches through that same dispatch path. `harness_checkpoint.py` validates shared receipts, and `harness_learning.py` handles skills, experience and memory. |
| `scientific_review.py` | Review API and lexical numeric anchors. `scientific_review_citations.py` owns citation syntax and scope, `scientific_review_trace.py` matches numeric witnesses, and `scientific_quality.py` maps recorded warnings to review issues. |

Development-only [benchmarks](../../scripts/benchmarks/README.md) live outside the
deployment root. No route, asset path, provider policy, or database schema is
changed by this source layout.

## Tracing an unconfirmed operation

Search the Vercel function logs for `office_failure`. Each event has a fixed
`error_code`, `module`, `function` and `stage`; events within one Cloud request
share a server-generated `trace_id` and include elapsed milliseconds. For
example, `harness_step_checkpoint_unconfirmed` identifies a missing durable
receipt, not authority to replay the step. `search_ncbi_release_unconfirmed`
means the lease remains bounded by its existing expiry. Expected user input
rejections use the existing HTTP response, not an added diagnostic event.

These logs exclude prompts, drafts, request bodies, identity and credentials,
provider replies, and raw exception messages. They do not change API responses,
authorization, or retry policy. Incomplete results still require a checkpoint
read or the existing human review.

---

# Native Search Harness · 2026-12-11

Production `a0021c7` (PR #82) is READY. Sofia Native Search → Mia completed 2/2 actual nodes and survived reload. Search used zero model tokens; Mia returned HTTP 200 with 1,200 tokens total. Current coverage is one imported public snapshot; no query-time crawl. Human citation-format review remains required because the draft used the full source ID rather than the excerpt ID. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md) for CI, source/packet/request evidence and rollback. Runtime mesh animation remains pending; older local-only notes below are historical.

---

# P1 Unified Harness · 2026-12-10

The P1 execution layer extends existing ai_workflows with durable DAG nodes and scoped memory, then reuses account_ai/live_ai and scientific_runtime. Browser requests still use the same Google session/HMAC/OIDC boundary. See [P1 Harness acceptance](P1_HARNESS_ACCEPTANCE.md) for boundaries and diagrams.

---

# Kiến trúc mục tiêu

## Checkpoint 04/12/2026 — canonical routes and offline inputs

Committed api/cloud.py now directly dispatches account_ai and device_gateway with the existing session/origin boundary; both features remain disabled without reviewed configuration. Historical patch scripts are idempotent compatibility tools. Both legacy office_graph live modes fail closed; there is no new LangGraph live executor.

Vercel buildCommand runs build_ui.py, verifying asset-manifest.json against 126 committed public assets without network. Recovered UI authoring copies are SHA1-identical to maintenance sources. prepare_offline_preview.py packages only Git-tracked current working-tree bytes with a SHA256 manifest; local private/untracked files are excluded. This is a reproducible development package, not exact latest Production parity.

services/local_engine/exports.py produces reviewed evidence notes in DOCX/Markdown/LaTeX/BibTeX locally. It does not imply live drafting, independent citation verification, PDF export or device sync. Windows browser File API research now includes bundled PDF/DOCX/XLSX parsers and successful synthetic Windows Edge tests; native NTFS grants remain absent.

Implemented development boundary: `services/local_engine/files.py` supplies in-process read-only POSIX folder capabilities and deterministic CSV evidence; `queue.py` supplies local SQLite DAG claims/checkpoints. The CLI only exports inventory/evidence JSON. These modules are not deployed to Vercel or connected to the 3D UI. External tasks cannot be claimed. Cloud/device authenticated transport and permissioned evidence sync remain future integration work. See `LOCAL_ENGINE.md`.

Vercel web and Windows desktop share agent schema and evidence contract. Laptop reads only explicitly granted folders; local deterministic processing produces evidence IDs and metrics. External LLM calls require consent for data disclosure and server-managed credentials. Cloudflare gateway handles identity and durable jobs; device connects outbound over HTTPS. No exposed laptop port, no Ollama. Local tasks remain local until approved for transfer. Laptop off: cloud can only run jobs with previously approved synced evidence. Rule-based checks, human review and draft/export remain separate from LLM generation.

## P1-A checkpoint

P1-A layers deterministic planning and checkpoint interpretation over the existing Harness. The same project/owner claims protect execution and append-only DAG revisions; no parallel gateway or database. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).
