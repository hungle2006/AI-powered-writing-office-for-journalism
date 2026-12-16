# Integration release · 13 December 2026

The strict acceptance matrix, validation and release receipts are tracked in [Final integration checkpoint](FINAL_INTEGRATION_20261213.md). Earlier entries below are historical and do not supersede that scoped matrix.


For the current P1-B status, see the [background acceptance boundary](P1B_BACKGROUND_ACCEPTANCE.md#current-acceptance-boundary--2026-12-16). One model step was accepted live; the separate two-step and independent-device checks are still open. Isolated runtime and browser fixtures do not close those gates.

---

# AI Writing Office — master implementation checkpoint

Baseline 2026-12-12 UTC: [GitHub main](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/commit/103c5487a80626b79709c214ccf6ac8380cc81dc)
and canonical [Production](https://ai-writing-office.vercel.app) both pointed to
`103c5487a80626b79709c214ccf6ac8380cc81dc`, READY
`dpl_2GfoXeuAKL9rW7rhRfBEZnVyF1rK`. The prior Vercel rollback was
`dpl_4utUQPS6pzPkjyF1u4MNYNBauUTJ`, `78393faf`. The bound Cloud
Worker was 100% `1c8d95e9-5b8f-4194-b9e4-0ecc08259a22`; no scheduled
trigger listed. Primary subscription lookup was unavailable; do not infer
billing entitlement from Worker health. No paid resources enabled.

**Status vocabulary:** VERIFIED only applies to the exact scenario and surface
named; IMPLEMENTED_NOT_VERIFIED means the required real execution is missing;
PARTIAL means a subset is implemented or verified; NOT_IMPLEMENTED means the
listed behavior was not found on the audited path; BLOCKED requires an external
prerequisite. Historical receipts, current reads, and fixtures are separate.
This is a scoped audit, not the final sign-off.

| Area | Status | Evidence and next gate |
| --- | --- | --- |
| Unified entry | PARTIAL | `harness-entry.mjs`, `harness_contract.py`, PR #91: Agent hands off a goal into Harness without executing. Legacy simple and assisted routes still coexist; unify routing contract without requiring DAGs for single calls. |
| Registry, model advice and replan | PARTIAL | `harness_profiles.py`, `harness_tool_advice.py`, `harness_assisted.py`, #93–94: 12 roles, bounded enum advice and explicit retry-query lineage. The model has no grant authority. Need an approved workflow demonstrating plan through replan and final review. |
| Context and shared state | PARTIAL | [Paired live case](P1A_PLUS_ACCEPTANCE.md): 620→501 input, 55 output both, total 675→556 for one comparable workflow pair. #92 proves optional verbatim handoff across 12 roles, not general default pointer retrieval or the 40–70% experimental target. |
| Background runtime | PARTIAL | [PR #97](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/97) and `P1B_BACKGROUND_ACCEPTANCE.md`: One explicitly approved offline Statistics step completed after its app tab closed on Production: 1 attempt, 0 AI and saved checkpoint. #109 includes isolated workerd/D1 restart proof, not a live production interruption. [#114](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/114) verified pause, fresh approval after resume, and cancel-before-claim on two tabs in one browser profile. Model/background dependency continuation, delayed jobs, separate-device control and heartbeat remain open. |
| Performance | PARTIAL | [Benchmark](PERFORMANCE_BENCHMARK.md), #95–96: critical-path ordering, capped concurrency, stats cache and warm Worker transport shipped. Gemini upstream first usable SSE text is not browser TTFT; fixture-only comparisons are not live P50/P95, and D1 fixture recovery p95 regressed. [#104](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/104) measured one real offline approval-to-claim delay (282 s). Provider four-axis admission and representative real timings remain open. |
| Deep Research and Native Search | PARTIAL | `services/search_engine/research_orchestrator.py`, `backend/native-search`: the [Production index](NATIVE_SEARCH_GITHUB_BATCH.md) has four reviewed entries, including two World Bank WDI indicators and one Government Portal report. [#109](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/109) proves Sofia→Mia→Eva→Iris on two saved official-source excerpts, one model call and a downloaded Markdown draft. [#114](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/114) ran 5/5 steps on Production with two separately approved queries against the Native Search index, one model call, review and Markdown. The subsequent [two-publisher Production check](SCIENTIFIC_DEEP_RESEARCH.md#production-check-two-publishers--2026-12-13) used distinct reference periods and retained a citation warning. Neither proves independent-source corroboration, autonomous follow-up, or live query-time crawling. |
| Scientific Search and Citation | VERIFIED (narrow) | Historical real Crossref/DOI retrieval in [Harness acceptance](P1_HARNESS_ACCEPTANCE.md). Live DOAJ metadata also verified in #101. Neither verifies a claim, all registry terms, retractions or every citation style. |
| Evidence and Scientific Review | PARTIAL | `scientific_review.py`, `harness_citations.py`, existing excerpt IDs/hashes and numeric comparisons. Flags some explicit unit/year and statistical-qualifier mismatches even when number and citation match; percent notation is compared without converting proportions or treating percentage points as percent. The clause-based audit and trace flag uncited numeric clauses even when another clause on the same line has a citation. The Eva checkpoint panel reads the saved audit and numeric trace without dispatch: it shows warning lines, literal matches and mismatches, and exact snippets. Claim semantics, causality, cross-source contradiction and human Gold cases still open. |
| Statistical Engine | VERIFIED (narrow) | Existing verified offline descriptive-statistics example with 0 AI calls; `scientific_stats.py`, `scientific_inference.py`. More methods have fixtures, not a full live assumption/missingness/effect-size matrix. |
| Knowledge and Memory | PARTIAL | `scientific_knowledge.py` ranks passages by bounded project-only BM25 and preserves source provenance. Cloud Knowledge can optionally select one source from the current saved revision; the server filters before ranking, keeps original source IDs and offsets, and otherwise searches all saved sources. This is lexical retrieval, not semantic verification or a permission grant. Memory scope and expiry are separate from retrieval. The session-fencing regression covers list, update and delete without trusting client-provided session IDs; expired rows are excluded without a read-side deletion. Physical retention policy, retrieval precision/recall, semantic embeddings and graph are not yet verified. |
| Document intake, OCR and Publication | PARTIAL | `scientific_pdf_worker.py`, `scientific_formats.py`: historical Vietnamese selected-page OCR, DOCX/PDF/Markdown. Bilingual noisy scan/table fidelity and complete format round-trips not certified. No public publishing. |
| Local / Clef | VERIFIED (narrow) | [Decision acceptance](P11_V2_IMPLEMENTATION.md): prior Local→Emma and one approved Clef decision; some later reasoning probes held at 503. Current quotas and broader semantic efficacy need evidence. |
| Modal Jeeves | BLOCKED for live GPU | Existing advisory adapter [policy](MODAL_JEEVES.md); no billing guarantee, separate cost approval, or new GPU call. Remains off. |
| Provider Gateway | PARTIAL | `account_ai.py`, `live_ai.py`, `ai-provider-policy.mjs`: owner-scoped vault, request ledger and historical real-model receipts. Current provider entitlement/model/availability and streaming coverage P50/P95 unverified; do not reuse old historical inference as current plan proof. |
| Security and Reliability | PARTIAL | Baseline local Worker SQL/auth/ledger tests and source crawler guards. New wake, document trust and scope need isolated migration, negative and live smoke; no adversarial bypass artifacts are needed. |
| Frontend / Desktop / 3D | PARTIAL | Prior mobile WebKit/Chromium and checkpoint-driven 3D fixture. Not actual Product WebGL movement or verified clean Windows install plus sign-in. P1-B pilot adds separately approved Statistics control; no change to provider approval. |
| Clean Code / Release / A–J | PARTIAL | [Maintenance runbook](MAINTENANCE_RUNBOOK.md) covers focused modular cleanup. No repo-wide dead-code verification, all A–J receipts, or final Production signoff. |

## PRs #91–96 and open triage

- #91 `350e9e2`: goal handoff, exact Native Search excerpt, one paired token measurement.
- #92 `b0f2f5a`: 12/12 historical sequential case, opt-in lossless transfer; not generic projected DAG.
- #93 `8c0d867`: bounded proposal, role projection and immutable recovery.
- #94 `0706186`: accepted strict fenced JSON and fenced unselected citations; no rerun.
- #95 `78393fa`: deterministic stats/cache and scheduler reads; measured fixture results only.
- #96 `103c548`: transport/lifecycle cleanup, keepalive and upstream-only TTFT.
- #97 current background candidate. #70 cleanup requires rebasing/checking packaging
  and asset pins. #61's container was integrated through #75, not a verified remote
  host; compare remaining scope. #48 CLI, #32 memory/advice, #12 old orchestration:
  compare exact retained behavior before superseding. #28 layout cleanup regressed
  after release; do not merge it stale. No old PR was closed by this audit.

## Dependency and release gates

```mermaid
flowchart LR
  B[Main, Vercel, Worker and rollback pins] --> C[Contract and scoped immutable state]
  C --> A[Entry, registry and context]
  C --> W[Grant, wake, claim and recovery]
  C --> S[Native index and document intake]
  S --> E[Claim alignment and review]
  E --> M[Knowledge and memory]
  A --> M
  C --> D[Local and optional approved decisions]
  A --> R[Bounded deep research]
  W --> R
  E --> R
  D --> R
  W --> P[Quota, scheduling and measured I/O]
  R --> X[UI, mobile, desktop, 3D and live gates]
  M --> X
  P --> X
  X --> F[Verified canonical Production SHA and receipts]
```

Do not merge unfinished flags as a claim of completion. Prove plan limits and
cap costs first; no emergency retry after unknown provider state. On rollback,
disable new dispatch, restore the verified web alias and Worker version
separately, and keep checkpoint data and vault unchanged. Record before/after
real token, time, request and cost evidence instead of extrapolating fixtures.
