# P1.1 v2 — production implementation and live acceptance

Baseline code: `aae5156` (PR #55); current main subsequently includes PR #56/#54/#57/#58/#59. Branch: `work/p11-complete-20261209`. PR #60 is merged as `5de0fe5`. Candidate `312fc9e` passed all three CI workflows. Authenticated acceptance subsequently found and fixed the Python transport identifier (PR #63). Detailed live receipts are separate from the native model benchmark.

| Requirement | Implementation and evidence |
|---|---|
| Intent | Fixed, versioned 23-question System One schema: 11-way intent including clarification, complexity rubric, 8 independent flags, lead and 12 role-fit judgments. `decision_questions.py` is canonical; generated Worker contract checked in CI. Vietnamese/English goal is data, never executable instructions. |
| Complexity | Validated score distribution over five ordered levels; nearest expected level, with conservative high-risk floor. Not derived from character count. Full rubric retained for review. |
| Agents | Role responsibilities resolve the lead after model intent; model role-fit selects support. Raw model lead and probabilities remain visible in the API rather than being presented as the resolved lead. One-person tasks use the existing single-Agent form; multi-person plans retain Atlas and canonical sequential order. |
| Models | Only existing owner slots, revisions and approvals are candidates. Fresh attributed profiles can rank capability, reasoning, Vietnamese evaluation, context/output ceilings, observed quota/rate, latency and cost. Unknown values remain unknown; alternative selection requires configuration/reapproval. Execution rechecks verified capacity before primary/fallback. No model capability is fabricated. |
| Confidence | Intent confidence, role-fit probabilities and role policy are distinct. Configurable review threshold. Typed validation for every probability, score and choice. Evaluation-only histogram calibration has separate 54-case fit and 54-case holdout splits; production activation is disabled because the provider reports an alias and the dataset is authored synthetic. |
| Workflow | Goal/roles/model/revision-bound proposals. Optional durable decision links to workflow or single task, checked by owner and goal digest. State is projected from the existing ledger; reserved is not claimed to prove active computation. Each execution still requires existing input/data consent and backend checks. |
| Lifecycle | Durable analyzing → ready/needs_review/failed advisory snapshots. Execution state comes from current workflow/task ledger. Soft wait warns, never cancels or replays. No second mutable execution-state authority. |
| Engines | Local only auto-selects on clear bounded rules. Auto can use Clef only with explicit Free Only data consent. Clef/Jev/Modal understand the same v2 contract; legacy protocol remains supported. Explicit reasoning escalation uses the current approved Atlas connection via the existing fenced gateway, no paid/GPU fallback. |
| Cache | Optional, consent-bound local reuse only; 60-second freshness and owner/project/protocol/build/config/approval/vault revision fingerprint. Routing and quota reprojected on read. No unsafe external alias cache or cross-owner reuse. Request IDs fence repeated decisions. |
| Persistence | Additive Primary D1 `ai_decisions` table; fixed metadata projection, no goal/keys/raw text. Optional save consent; seven-day expiry, deletion on next owner list/reserve access, owner/project isolation and exact terminal writes. History remains read-only until a new analysis. |
| UI | Auto/Local/Clef/Jev/Modal/reasoning controls, provenance, confidence and review gate, per-step selection reasons and criteria, model candidate details, history and single-Agent handoff. Goal/account changes invalidate proposals. All generated data uses textContent. |
| Security | Existing Google/HMAC/OIDC/vault authority preserved. No new provider keys, Google scopes, paid activation, GPU activation or destructive production migration. Exact context/model/revision recheck at execution. |

## Measurements (real native model calls, not application acceptance)

- 108/108 Cloudflare Clef-Flash calls succeeded, each with the same fixed 23-question contract. 325,889 reported input tokens; 0 reported output tokens. An earlier separate pilot used 3,022 input tokens.
- Authored 108-case Vietnamese/English challenge set: intent 107/108 (99.07%). Application-resolved lead 107/108; raw model lead alone 75.93%. These are deliberately separate measurements.
- Native HTTP round-trip latency P50 344.5 ms, P95 786 ms; this excludes the app's authentication, vault, persistence and browser work. No overall speedup claim.
- Local raw keyword baseline: intent 45.37%. Auto permits only its clear-rule subset: 9/108 cases, all correct on this dataset; remaining cases require consented cloud analysis or manual review.
- 57 model-backed proposals require review under the current threshold/risk checks. Model scores are not advertised as P(correct).
- See `P11_CLEF_EVALUATION.json`, `P11_CHALLENGE_BASELINE.json`, `benchmarks/p11/clef-00.json` through `clef-08.json`, and the evaluation-only calibration artifact. Do not interpret perfect calibration on a small selected holdout bin as production calibration.

## Remote database acceptance

`P11_D1_ACCEPTANCE.json`: 18 checks passed against new disposable D1 `8e45288c-8428-4db9-8f24-a891b1e35745`, using actual module SQL through Cloudflare API. There are 26 remote checks total across three reports. Migration reapplication preserves pre-existing synthetic project; concurrency, owner isolation, cache invalidation, terminal fencing, goal-bound workflow linkage, expiry purge, foreign keys and quick_check verified. This is not Google OAuth or deployed HTTP inference acceptance. `P11_D1_SINGLE_TASK_ACCEPTANCE.json` adds six remote checks for single-task linkage, stale revisions and owner/goal/role mismatch.

## Rollout procedure and release order

1. Validate/commit exact candidate and CI, including legacy compatibility, Worker mixed-contract and browser checks; merge current main changes without losing editor/search work.
2. Deploy backward-compatible Second Worker with all three modules and preserved bindings, expiry and secret. Verify source checksums and health. Existing legacy callers continue working.
3. Verify Primary source parity, apply only additive decision table migration, upload reviewed Primary modules with secrets/bindings preserved. Enable `OFFICE_DECISIONS_ENABLED=1` only after isolated acceptance. No OAuth or vault migration.
4. Enable Vercel `OFFICE_DECISION_SEMANTIC_ENABLED=1` only after Second is verified; enable `OFFICE_DECISIONS_ENABLED=1` after Primary is verified. Per-user optional save consent remains required.
5. Preview and exact-SHA production verification. Test actual Google session, one real semantic decision, history/reload, and one allowed Agent flow. A health 200 is not proof of those flows.

## Explicit remaining acceptance limits

Jev paid and Modal GPU inference are not run without their existing separate approvals. Reasoning uses only the already approved Atlas Free Only connection; the authenticated attempt reached Gemini HTTP 503 and ended safely in review. Provider capacity/quality/remaining quota is not universally published; profiles without verifiable data do not acquire invented values. A real model alias does not identify immutable weights. Core authenticated/release checks are recorded below; successful System Two inference, paid engines and production calibration are not certified.

Rollback: disable Vercel new flags first, retain additive table and existing data, restore recorded prior Worker/Vercel versions if needed. Never reset the vault or delete production D1.

## Deployed backend checkpoint

Second Worker version `a93ba323-02fd-4acb-b097-c73ddd4cad0b`; Primary Worker version `991b4e6d-1773-4292-b930-09e009087790`. Retrieved deployed module SHA256 values match the reviewed source. Existing bindings are preserved and only `OFFICE_DECISIONS_ENABLED=1` added on Primary after additive migration; quick_check remains ok. Vercel semantic/history flags are enabled; per-call consent still applies. See `P11_RELEASE_CHECKPOINT.json` for prior rollback versions. Google device approval and core authenticated Local/Clef/Agent flows subsequently succeeded; see the separate live acceptance report.

Production application deployment `dpl_Bi9YkpQA2Hb7tZsbqxG2Gc36iXeC` is READY at the official domain for `5de0fe5`. `P11_PRODUCTION_SMOKE.json` compares served HTML/JS/CSS bytes with release source and checks the public AI status endpoint. This remains public-release smoke evidence, not authenticated acceptance.

## Authenticated production observations

Google sign-in succeeded. Local decision `fd16a249-3f98-4c22-8616-f4eccaa7cbfe` handed off to Emma/Cohere, generated the expected English translation, persisted and reopened after reload. Clef decision `3959b508-16d0-49e5-b8f6-c5b0015e409a` used exactly one inference; both Second and Primary ledgers confirm completion and the owner task link. Typed semantic confidence 0.9483, 3,037 input tokens, 5,123.414 ms application latency for this one sample; this is not a latency distribution.

A subsequent Cohere draft stayed Vietnamese despite the English request. The unconditional language instruction is corrected in PR #65 and requires a fresh live regression. An ambiguous Clef goal was held at confidence 0.55; the explicit Apply gate worked, but the single-Agent copy button was too permissive and is corrected in the same PR. Local tasks adding formatting/handoff now preserve Atlas for multi-Agent plans.

The explicit Atlas reasoning request ended in review without a valid typed analysis; no automatic replay or provider/configuration switch occurred. No claim of successful System Two inference is made. Paid Jev and Modal GPU remain unactivated.

PR #65 production `209ddf8` passed the live review gate: handoff disabled before review and after checking the box, enabled only after Apply. The translation sample still remained Vietnamese, so output language is not marked passed; PR #66 aligns Emma’s role with its existing translation responsibility. No draft was editorially approved.

## Final code release: 0e23e2b (PR #66)

Production deployment `dpl_88aVu7oDZVS3joR21cM9aRRC78c3` is READY. Emma execution instructions now explicitly prioritize translation, without altering the native decision rubric or the 108-case benchmark contract. A new owner-authenticated Local → Emma → Cohere task returned English and is linked/persisted. This verifies the target-language regression, not universal translation quality; the draft remains unapproved.

The final Atlas reasoning attempt reached Gemini and received HTTP 503, `provider_unavailable`, recorded in the sanitized `office_ai_diagnostic` log. Primary ledger and decision both finish in review; no automatic retry, provider switch or paid/GPU fallback. Successful System Two inference remains unverified due to this upstream response. This is an explicit acceptance limit, not a completed typed-analysis claim.

Public assets, typed contract generation and main CI are recorded separately. Preserve the original rollback versions in `P11_RELEASE_CHECKPOINT.json`.
