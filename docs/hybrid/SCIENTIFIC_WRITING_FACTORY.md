# Scientific Writing Factory — roadmap and bounded first implementation

Baseline: 2e8e86b20e046a62d46d25ba62e4eeb082aafd6f. One Unified Harness, the existing twelve roles and seven Scientific Engines. This is not a new runtime or an assertion of automatic scientific verification.

| Phase | Work | Acceptance gate |
|---|---|---|
| P0 | Audit role prompts, selected skills and existing policies; classify machine-checkable rules | Inventory of real prompt assembly and policy boundaries; no removal of evidence or output budget |
| P1 | Derive deterministic repair triage from saved citation, numeric and claim reports | Deduplication, scope, incomplete/truncated status, literal display, no extra requests |
| P2 | Evidence-first writing with exact selected source/version bindings | A real evidence-backed draft, no invented citation IDs, source offsets retained |
| P3 | Scientific quality gates | Coverage and failures recorded separately from human approval, no false scientific verification |
| P4 | Targeted revision through the existing append/approval path | Exact draft hash and selected passages bound to a reviewed repair; preserve unaffected text and recheck dependent conclusions |
| P5 | Learn validated repair procedures through existing scoped memory/skills | Replay evaluator per skill family, exact approval, no unverified conclusions as experience |
| P6 | Measure matched workflows | Same task, provider, model and output budget; actual quality, token and time evidence with sample size |
| P7 | Owner-approved live production workflow | Real sources, review, targeted revision, final export and recorded receipts; no paid resources |

## P1 first increment

The existing review checkpoint already contains citation warnings, numeric traces and claim-attribution records. The browser derives a bounded advisory queue grouped by role, action and original line number. Oliver checks IDs, Kai checks excerpts, Sofia locates evidence, Eva checks numerical mismatches, Leo checks explicit statistical quantity/comparator/sample/denominator cues and Hugo reviews semantics/causal reasoning. Mia may revise only after the issue is resolved; the existing human approval remains required. Unknown classifications route to manual review. Missing or truncated reports explicitly report limited coverage; no absence-of-warning claim implies acceptance. Exact evidence and original details remain visible.

No new request, persistence, model prompt, grant, workflow node, or checkpoint schema is created by the queue. This preserves prior approval, checkpoint budgets, output token budgets, and model routes. No automatically written or submitted article is introduced. P1 is an advisory increment, not a completed targeted revision runtime. The later phases remain subject to implementation and real acceptance.

Tests: JS routing and rendering fixtures; Harness browser reads saved reports without network calls. Fixture results are not production scientific or model benchmarks.

## Follow-up: actual scoped evidence delegation

When the reviewed checkpoint is completed, the same project revision and queued workflow remain current, the existing assisted limits permit an append, and the role/catalogue allows evidence lookup, the repair queue offers an explicit saved-source query for Sofia or Kai. It calls the existing owner-scoped delegate operation with the review task ID and exact workflow version. The Worker still checks communication capability, revision, role, budget and duplicate action. It only appends a tool node; no external search, provider request or draft write occurs. The owner must separately preview and approve the step. Unknown or stale outcomes require reconciliation, not replay. Completed or otherwise non-writable workflows stay read-only. Other review categories remain advisory; targeted AI revision needs a separate server-side exact-draft/patch contract.
