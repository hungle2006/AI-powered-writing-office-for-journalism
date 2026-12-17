# Integration release · 13 December 2026

The strict acceptance matrix, validation and release receipts are tracked in [Final integration checkpoint](FINAL_INTEGRATION_20261213.md). Earlier entries below are historical and do not supersede that scoped matrix.


For the current P1-B status, see the [background acceptance boundary](P1B_BACKGROUND_ACCEPTANCE.md#current-acceptance-boundary--2026-12-17). Two independently approved model steps completed on canonical Production after closing their task tabs. Whole-browser termination and recovery on a separate authenticated device remain unverified.

---

## V1.0 completion tracker · December 17, 2026

Receipt baseline: `ed2bada6e971c3c560e487c49a87ad17ca5c7cf4`, Vercel
`dpl_CyDxasB4qKqVrU8ktEfF7VoGNmbo` at the canonical domain. The exact [safety](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/50065006769) and [Graphify](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/50065006781) push workflows passed. Deployment readiness and scoped receipts do not satisfy whole-goal acceptance. This V1.0 numbering is current; the older P0–P9 matrix below is historical.

| ID | Goal | Status at baseline | Verified scope and remaining gate |
| --- | --- | --- | --- |
| 01 | Scientific Writing Factory | PARTIAL | Historical 4/4 saved-source draft/export and separate 3/5 discovery run; no current complete research, revision, human sign-off and export receipt. |
| 02 | Mia and provider streaming | PARTIAL | Historical HTTP 200 followed by an in-band failure; cause unconfirmed. The new `CONTINUATION` regression keeps only visible draft text for review and does not make another request. 198 local transport/account/Harness tests passed. A later separately approved synthetic pilot saved two complete STOP-stream outputs on Free Only; the historical failure cause and the full source-backed Factory still need verification. |
| 03 | Multi-step background AI | PARTIAL | [Canonical synthetic pilot](P1B_BACKGROUND_ACCEPTANCE.md#live-two-step-production-receipt--2026-12-17): two dependent steps, one separately approved admission each, both saved after their task tabs closed, 1,010 total tokens. Whole-browser termination, independent device recovery and live interruption controls remain unverified. |
| 04 | Twelve Agents | PARTIAL | 96 role/tool permission combinations tested, not live output and handoff coverage for all roles. |
| 05 | Native Search | PARTIAL | Narrow approved snapshots and search receipts; #308 fixed snapshot batch held at robots verification. No bypass. |
| 06 | Scientific Deep Research | PARTIAL | Separate metadata, licensed full text and provenance tested narrowly; no current gap-driven multi-round end-to-end receipt. |
| 07 | Scientific Review | PARTIAL | Numeric and citation gates available; #365 aligns p-value and citation line numbers. Human scientific review and independent precision/recall evaluation remain. |
| 08 | Evidence and OCR | PARTIAL | Scoped licensed PMC receipts and OCR/PDF fixtures. Difficult scans, layouts and full publication provenance are not fully verified. |
| 09 | Citation | PARTIAL | Narrow DOI and excerpt checks; manuscript bibliography, attribution and notices of retraction/correction need full scoped checks. |
| 10 | Knowledge | PARTIAL | Deterministic retrieval and scoped evidence available; independent ranking metrics and lifecycle/permission acceptance remain. |
| 11 | Statistics | PARTIAL | 18 choices exposed, with bounded independent reference checks for selected methods; not 18 live or complete acceptance receipts. |
| 12 | Publication | PARTIAL | Saved-source Markdown and deterministic DOCX receipts; complete current manuscript acceptance, human sign-off and all formats remain. |
| 13 | Adaptive intelligence | PARTIAL | Scoped skills and evidence-gated repair retention tested; controlled live strategy comparison remains. |
| 14 | Provider gateway and quota | PARTIAL | Existing gateway, request ledger and Free Only gates; exact current provider/model quota and inference coverage remain. |
| 15 | Modal Jeeves | BLOCKED | Keep inactive unless authentication and zero-cost compute entitlement are verified; no GPU activation. |
| 16 | Hybrid workspace and Windows | PARTIAL | Pinned installer verified in disposable Windows CI; no physical-device setup, pairing and session recovery receipt. |
| 17 | Security, privacy and reliability | PARTIAL | Owner scope, exact approval and recovery contracts have isolated tests. Full defensive release acceptance remains open. |
| 18 | Harness performance | PARTIAL | Bounded local and historical timing observations; matched live P50/P95 with equivalent quality and output budget still needed. |
| 19 | Codebase and maintenance | PARTIAL | Production was 63,599 scoped lines including tests at `01b1993`, vs 62,778 at the frozen cleanup baseline. No 50% claim; preserve tests, recovery and rollback. |
| 20 | UI/UX and final release | PARTIAL | Canonical release and scoped mobile/desktop/Graphify checks verified. The 12-page, 3-engine, 7-width acceptance sweep and other V1.0 gates remain. |

The Gemini parser recognizes an incomplete continuation according to the [Gemini candidate finish reason contract](https://ai.google.dev/api/generate-content). It does not request another generation, expose continuation state or change the approved input/output budget. This does not diagnose or replay the historical failure.

## P0–P9 delivery matrix · 2026-12-16

Audit baseline, not the latest-release pointer: main
`214ec0d7b8589d8af5667dae23f368f6dbd00188` matched canonical Production
`dpl_q7c75JoA5Hv9WXxGtEGJjtxdatcw` (READY). Exact push checks: Graphify
[49739960305](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49739960305),
Local engine and AI safety [49739960146](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49739960146),
Mobile WebKit [49739960191](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49739960191)
and Hybrid source recovery [49739960197](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49739960197).
Cloudflare still served Worker version `a54b2444-d67a-43ee-8390-01dd39ea9740` at
100%. These checks used existing services and introduced no paid resources,
provider requests or migration. Live receipts below are narrower than CI.

| Phase and pyramid layer | Status | Evidence at audit baseline and next release gate |
| --- | --- | --- |
| P0 Provider/streaming · Codebase | PARTIAL | `live_ai.py`, `account_ai.py`, [Factory](SCIENTIFIC_WRITING_FACTORY.md#later-saved-run-check--2026-12-15), #266: historical HTTP 200 followed by in-band failure. New bounded diagnostics do not establish the root cause of that saved run; no replay. Any live reproduction needs a newly approved request. |
| P1 Quality gates · Static analysis / Verification | PARTIAL | `scientific_review.py`, `scientific_factory.py`, #250/#253: deterministic gates separate flagged issues from human decisions; statistics was `NOT_CHECKED` at audit baseline. Gate results do not certify scientific claims or valid study design. |
| P2 Writing Factory · Verification / Human Review | PARTIAL | Saved live workflow 3/5 (discovery, DOI, licensed evidence). Missing completed draft, Eva review, focused revision, human sign-off and export for that run. |
| P3 Deep Research · Codebase / Verification | PARTIAL | `live_search.py`, `research_orchestrator.py`, [Deep Research](SCIENTIFIC_DEEP_RESEARCH.md): separate metadata, full-text and exact evidence. Licensed NCBI scope has a narrow live read; no fully accepted, budget-bounded multi-round gap-driven workflow. Private runner production execution is BLOCKED until an eligible runner is enrolled and approved. |
| P4 Algorithms · Verification | PARTIAL | `scientific_stats.py` / `scientific_inference.py`: 15 existing methods (descriptive, Pearson, linear regression, paired sign, paired/Welch t, ANOVA, chi-square, Spearman, Fisher, Cohen's d, Holm, BH, Mann–Whitney and Wilcoxon). #288/#290 use independent exact fixtures; the live descriptive-statistics receipt does not verify all methods. Ranked retrieval and DAG capabilities have narrower tests; evaluate requested gaps rather than adding duplicate algorithms. |
| P5 Agent coordination · Prose / Human Review | PARTIAL | `agent_registry.py`, `scientific_factory.py` and [P1-A+](P1A_PLUS_ACCEPTANCE.md): historical 12-role sequential case is not a complete contemporary live Factory workflow. Skills are scoped and versioned; approval and revocation remain distinct from use. |
| P6 Background and recovery · Codebase / Human Review | PARTIAL | [Background acceptance](P1B_BACKGROUND_ACCEPTANCE.md#current-acceptance-boundary--2026-12-17): historical live offline Statistics and one Free-only model step, isolated Workerd/D1 dependent grants, [#295](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/295) browser fixture for signed-out/owner checkpoint recovery. At the later V1.0 receipt above, live two-step dispatch passed after tab closure. Whole-browser termination and other-device verification remain open. |
| P7 Performance/tokens · Codebase | PARTIAL | [Benchmark](PERFORMANCE_BENCHMARK.md): bounded scheduling/transport metrics and historical paired case, not representative current matched live P50/P95 with equivalent quality. No output-budget reduction. |
| P8 UI and Graphify · Static analysis / Human Review | PARTIAL | Baseline #296, exact push tests above: mobile/laptop browser coverage and Graphify snapshot. The dependency graph is not runtime/security proof; Windows clean install and full surface/device walkthrough remain open. |
| P9 Cleanup/security/release · Codebase / Static analysis | PARTIAL | Existing source, asset, owner-scope and Worker checks; no blanket security sign-off, 50% code reduction, or final product acceptance. Preserve current baseline and prior rollback candidate. |

The 12 role IDs remain Atlas, Sofia, Leo, Noah, Oliver, Kai, Mia, Eva,
Emma, Luna, Hugo and Iris. The seven engines' current acceptance is scoped:
Search and Citation have historical live discovery/DOI receipts; Evidence
has a licensed NCBI excerpt receipt; Statistics has a live descriptive pilot;
Knowledge and Scientific Review have bounded deterministic tests and limited
earlier workflow receipts; Publication has historical draft-export evidence,
not an accepted end-to-end export for the latest Factory run.
This matrix does not generalize those receipts to other roles, formats,
hypotheses, devices or providers.

### Implementation follow-up

- [#297](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/297),
  merged commit `1c934eb3460d917ab697bfa9d750b4246d4810e7`: enforces
  terminal SSE framing and distinguishes typed DNS, TLS and timeout errors.
  Local engine and AI safety [49741744619](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49741744619)
  and Graphify [49741744565](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/49741744565)
  passed. No live model call or retry; earlier Factory cause unresolved.
- [Statistical checkpoint check](SCIENTIFIC_WRITING_FACTORY.md#scoped-revision-increment-production-acceptance-pending):
  one eligible same-revision Statistics dependency can be recalculated offline.
  A mismatch fails; a match still requires human sign-off on assumptions and
  manuscript claims. Test fixtures do not verify a study or a new live workflow.

### Open PR audit at this baseline

21 open PRs before the new implementation branch. No old PR was merged or
closed solely by this audit.

| PRs | Disposition |
| --- | --- |
| #258, #256, #254, #251 | Older Tower/Start/editorial variants; superseded by approved visuals or conflict with current entry behavior. Do not merge as-is. |
| #208, #198 | Older Intelligence/Graphify UI; compare any remaining change against #209/#210 and current pagination rather than reverting the newer layouts. |
| #194 | Salvage candidate: draft private-runner integration. Reconcile the current queue/approval contract and obtain an eligible runner before production acceptance. |
| #182, #170 | Exact old live checks failed. #170 is an old Europe PMC full-text fixture; current approved full-text reading is NCBI PMC. Do not treat Git mergeability as a live pass. |
| #167 | Split out only unshipped work. Parts of robots policy and provider timeout handling already landed; do not revive legacy full-text behavior. |
| #137, #113, #112, #111, #110 | Compare remaining expiry, pause/lease, docs, runtime and statistical boundary cases with current tests and receipts; #137 had an exact WebKit failure. Re-derive only uncovered cases. |
| #70, #61, #48 | Split cleanup, container/operator contract and reviewed local CLI changes respectively. Recheck dependency/packaging parity, current runner need and consent before porting. |
| #32, #28, #12 | Earlier Atlas/runtime, shared layout cleanup and orchestration. Do not replace current Harness or ship outdated assets. Verify any still-useful behavior in isolated changes. |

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
