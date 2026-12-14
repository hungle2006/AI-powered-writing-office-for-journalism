# Final integration checkpoint · 13 December 2026

Baseline: main `e59a54acd837ad2886452116070c6cc4ce31c23c`, canonical Production READY `dpl_GRjayydHvWTwqNE4NWMeXrdevVe3`. Bound primary Worker at 100% version `50963811-c581-42ce-a5a5-96f0e7a8fdcb`; all ten downloaded module hashes matched baseline Git. Rollback retains this Worker version and web deployment; no migration is required.

## Implemented changes

- P1-A+: all 12 role profiles can resolve saved Native Search excerpts alongside other direct dependencies. Complete excerpts and IDs are preserved; conflicts/empty prerequisites reject; context changes require fresh exact approval. Detailed claim records remain saved without expanding model prompts.
- P1-B / P1-C: live exact Statistics approval cannot be superseded by stale preview. Newly committed grants schedule the existing signed wake immediately; duplicate approvals do not wake again. Existing Cron is recovery after delivery failure. No new queue, permission, provider, polling loop or migration.
- P2: approved query-time Europe PMC bibliographic metadata discovery, fixed HTTPS endpoint, 1–10 records, DOI normalization/deduplication. Exposed in Scientific Search. No full-text evidence claim or autonomous Internet crawl.
- P3: bounded clause-level claim attribution with stable IDs, source hashes, exact offsets/excerpts and human review status; numeric and causal-inference warnings retained. Exact verbatim attribution is explicitly narrower than factual support. Eva dashboard reads the saved report without inference.
- P4: overlapping whole-word BM25 passages preserve facts across former fixed-window boundaries. Source hashes/coordinates remain exact. Local six-case boundary corpus complete-excerpt recall@10 changed from 0/6 to 6/6; this is a deterministic authored fixture, not live semantic retrieval quality.
- CI explicitly includes new retrieval, claim, registry and saved-review UI tests.

## Acceptance matrix

| Scope | Status | Remaining gate |
| --- | --- | --- |
| P1-A+ / 12 roles | PARTIAL | Full approved live tool-advice/replan workflow and paired whole-workflow token benchmark |
| P1-B | PARTIAL | Model background, authorized dependency continuation, delayed jobs, heartbeat, separate-device interruption |
| P1-C | PARTIAL | Live immediate-wake timing, representative provider P50/P95 and all quota axes |
| P2 / Native Search | PARTIAL | Bounded Europe PMC live receipt; query-time full-text crawling, research gaps and noisy scans |
| P3 | PARTIAL | Semantic/contradiction quality and broader independently adjudicated gold data |
| P4 | PARTIAL | General retrieval precision/recall, semantic embeddings and physical retention |
| P5 | PARTIAL | Required A–P scenarios lack complete current Production receipts |
| Seven engines | PARTIAL | Existing narrow Statistics/Citation proofs remain; full OCR/export/method matrix pending |
| Local / Clef | PARTIAL | Historical receipts preserved; broader current live decision efficacy pending |
| Modal Jeeves | BLOCKED | No verified cost guarantee; GPU remains off |
| Provider Gateway | PARTIAL | Existing model choices and Free Only preserved; provider entitlement/quota/unknown outcomes need current live matrix |
| Security | PARTIAL | Exact scope/auth/session/SSRF regression tests; complete current live adversarial matrix pending |
| Desktop / Mobile / 3D | PARTIAL | CI browser regression and clean Windows install are separate gates |
| Clean Code | PARTIAL | Focused reuse; no unverified wholesale deletion or old-PR merging |
| Production | IMPLEMENTED_NOT_VERIFIED | Requires exact commit CI, compatible Worker release, canonical deployment and authenticated smoke |

## PR review

PR #119 stale-preview change is integrated with additional immediate-wake validation. #113 and #111 backend recovery and #110 statistical comparators are already present in baseline. #61 container functionality was integrated through later changes; current read-only Native Search index remains distinct from Internet crawling. #112 historical receipts are not new current acceptance. #70/#48/#32/#28/#12 remain unmerged: no stale source or old renderer was substituted into this release. Their remaining cleanup/CLI/advice/layout/orchestration scope is not declared completed.

## Evidence boundaries

Local fixture tests never prove a live model call. No model/key/effort/output allowance, OAuth, owner allowlist, billing, Vault/history or existing research is changed. No paid resource is enabled. Complete product acceptance is not claimed by this checkpoint.

## Strict acceptance update · 13 December 2026

Reference baseline `00f5a6777290be4502e7c401ea8f5061931d14da` matched canonical Vercel `dpl_2uWwmqDhSihdAh6rggkguhSuPFzW` at first inspection. Concurrent changes #134 (`ab849a6`) and #135 (`428fd98`) were incorporated with history intact. Before this candidate the Worker served `f6fae29f-70ee-47ed-8dd6-5eff8fdcd63c` at 100%. Owner sign-in and existing saved project revision 2 were observed on Production. Existing deployment history provides rollback; the model and provider quota flags remain disabled.

| ID | Status | Evidence and remaining condition |
| --- | --- | --- |
| P5-A / P2 | PARTIAL | Prior approved indexed research checkpoint remains recorded. An authenticated query to Europe PMC returned HTTP 502 for a public search and HTTP 503 for a separate public DOI. A direct small public API request returned HTTP 200. Licensed OA XML intake is implemented behind its disabled flag and exercises exact consent, section offsets and provenance in fixtures. Live full-text, gap detection and second round remain distinct acceptance steps. |
| P5-B / SE-04 | VERIFIED | Previously approved offline Statistics receipt completed once, mean 4, with zero model calls or network. This scope is descriptive statistics only. |
| P5-C / P1-B | IMPLEMENTED_NOT_VERIFIED | Exact model capsule is exercised in isolated workerd/D1 and the Python/Worker integration with a provider fixture. Requires verified account limits, an eligible unchanged primary route, production migrations and closed-browser inference. |
| P5-D / P1-B | PARTIAL | Isolated test starts a model with context from an already completed dependency under separate exact consent. Automatic continuation for an unresolved successor payload is pending. |
| P5-E / P1-A+ | PARTIAL | Assisted plan, tool advice, bounded DAG, gap/replan controls exist. Full live autonomous cycle is pending. |
| P5-F / P1-A+ | PARTIAL | 12 role profiles accept scoped checkpoint excerpts. Historical paired case recorded input 620→501 with output 55 unchanged. A broader whole-workflow token benchmark and the target range remain unverified. |
| P5-G / P3 | PARTIAL | Authenticated review returned one exact source attribution and held an overgeneralization for human review, zero AI calls. New labelled numerical context warnings scored TP19/FP1/FN0/TN22 on 42 authored cases. Independent adjudication and semantic claim verification remain open. |
| P5-H / SE-02 | PARTIAL | Historical selected-page OCR. Current bilingual noisy scans, tables and complete provenance matrix remain open. |
| P5-I / P4 | PARTIAL | BM25 v3 Top 1 hits 7/7 from 6/7, Top 3 precision 7/10 from 7/15, no-answer false hit removed in the historical authored fixture. Three false-positive passages remain. Semantic embeddings and live retrieval latency remain unverified. |
| P5-J / P1-B | PARTIAL | Local workerd restart, lost lease, duplicate/late delivery and immutable checkpoint tests. Production model recovery and cross-device control remain open. |
| P5-K / P1-C | PARTIAL | Shared optional RPM/TPM/RPD/TPD admission tested with fixtures across AccountAI routes. No new live entitlement or shared external usage was assumed. |
| P5-L / Decision | PARTIAL | Local and Clef have scoped historical proofs. Modal remains disabled pending a verified zero-cost entitlement. |
| P5-M / Registry | PARTIAL | 12 role contracts and previously configured roles. Current live execution per role is pending. |
| P5-N / Engines | PARTIAL | All seven are exposed in existing workspace. Scientific Search, Evidence, Citation, Statistics, Knowledge, Review and Publication retain their existing contracts and scoped tests. Comprehensive live acceptance remains pending. |
| P5-O / UI | PARTIAL | #134 and #135 CSS preserve scrolling. The baseline main WebKit run timed out on a keyboard scroll assertion; candidate makes the panel focusable and routes paging keys to the focused panel across browsers, with checks at 320, 390, 768, 844 landscape, 1024, 1440 and 1920px. Cloud browser reported WebGL disabled. Physical GPU and clean Windows installation are separate pending checks. |
| P5-P / Reliability | PARTIAL | Isolated SQL/owner/lease regression and verified deployment rollback candidates. Signed immediate Statistics wake has a live two-second queue timing sample. Full export, throughput and live adversarial/rollback exercises remain open. |

Cost for the added local/review acceptance was zero AI tokens. The existing Free Only provider settings are retained. No paid resource, paid fallback or GPU was enabled. CSS cleanup in #130 reduced its measured stylesheet subset by 0.72%. The requested repository-wide reduction is unverified. See the [Knowledge benchmark](KNOWLEDGE_RETRIEVAL_BENCHMARK.md), [numerical fixture results](P3_NUMERIC_CONTEXT_GOLD.md) and [exact background model gates](P1B_EXACT_MODEL_CAPSULE.md).

Open PR triage after #134 and #135: #113 and #111 have equivalent recovery behavior in #114 and later integration tests. #110 comparator checks are in the current review runtime. #112 is historical receipt reconciliation. #61's container and bridge have landed through later Search changes; its leftover deployment scope requires review before reuse. #70 needs cleanup rebasing and bundle measurements, #48 retains optional local CLI scope, and #32 retains separate experiments that must be compared against current memory and advice contracts. #28 and #12 predate the current navigation and orchestration. No stale branch was merged or closed.

## Scoped acceptance update · 14 December 2026

Baseline inspected: main `1cfa73f9a033783a1565d4338cf3e9ffc5c0a29d` and canonical Production `dpl_6zY4ftzYTeb6X1EnFVyuoZqEUBm4` (READY). These rows extend the earlier matrix only where there is newer evidence. No private query, record identifier, result text or session data is included.

| Scope | Current evidence | Remaining gate |
| --- | --- | --- |
| P1-B: closed-tab Statistics | **Verified narrowly.** The existing approved offline Statistics run completed once with zero AI calls. Pause/resume lease fencing and recovery after a persisted workerd restart are present in the main test suite; they are isolated tests, not production interruption evidence. | Closed-device model execution, separately approved dependencies and a real private runner receipt. Do not replay a job with unknown outcome. |
| P2: Sofia metadata discovery | **Verified narrowly.** The existing owner-approved canonical Harness run returned three Crossref and three Render arXiv candidates, with two settled checkpoints, zero AI calls and no outbound replay when reopened. The deployment and dispatch wiring are in [#197](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/197), [#199](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/199) and [#200](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/200). | Search hits are not evidence. Reading full text, checking claims and a gap-driven second round remain separate. |
| P2 / P3: approved full-text step | **Implemented, not verified end to end.** [#196](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/196) adds a separately entered and approved NCBI PMC step after search, with exact destination and no automatic fallback/replay. | An independently authorized Production read and provenance review. This does not prove that Europe PMC Full-text has recovered. |
| P1: private research runner | **Blocked for Production.** [#194](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/194) remains draft. A queued receipt contract is not proof of execution. | Private repo/tag, registered runner, compatible Worker/D1, exact owner approval and one observed Free Only end-to-end run. |
| P5: operational UI | **Verified narrowly.** [#202](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/202) and [#204](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/204) delivered directional Graphify and fixed-size search pages. [#203](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/203) shipped the owner-scoped Intelligence Center for 12 role profiles; fixtures cover permissions and usage representation. | Role profiles and fixture results do not establish authenticated live task execution per role or full product acceptance. |

No provider/model setting, worker, data or price plan was changed for this documentation update. Historical receipts and the passed narrow criteria above do not substitute for the remaining acceptance runs.
