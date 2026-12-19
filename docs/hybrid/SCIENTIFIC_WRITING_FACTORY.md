# Scientific Writing Factory — contracts and acceptance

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


## Scoped revision increment (production acceptance pending)

The next increment adds server-derived stable issues and seven independent quality gates, a structured evidence projection of completed declared dependencies, and a typed paragraph revision in the existing append/preview/claim/finish path. No new scheduler, credential store, corpus, paid resource or output-token policy is introduced.

`quality` binds the recorded review to one exact completed draft SHA. `repair_preview` resolves selected issue IDs, 1–4 paragraphs and 1–8 exact evidence excerpts. `repair_create` checks the owner, project/workflow version and exact scope digest before appending one Mia/Emma model step. Saving is not inference consent. The existing foreground exact preview and approval remain necessary; background grants cannot authorize these repair steps. The prompt includes only selected passages, issue reasons and selected source text/metadata. Missing metadata remains unknown. Context byte measurements are not token measurements; actual provider usage stays in the existing account diagnostic.

Strict JSON patches must bind the original draft/paragraph hashes. Duplicate JSON keys, out-of-scope IDs, overlapping changes, blank paragraph insertion and stale input are refused. Python and Worker independently reconstruct the revised text and check the same proof against the already recorded provider response. Unselected content and separators are preserved exactly, including Unicode and CRLF; the original draft is immutable. A lost finish acknowledgment recovers the recorded patch without another provider call. Recovery does not invent a missing scientific recheck; its checkpoint explicitly requires a new full review.

Ordinary completion reruns citation, literal numerical context and claim attribution over the entire revised draft. Quality results still require human semantic, statistical-method and publication approval. They are not scientific proof. Evidence packets retain exact excerpts, source/checkpoint/paragraph hashes, available offsets and metadata, and separate retrieval/provenance/hash integrity from semantic and human verification. No article corpus is created.

**Statistical Validation scope.** Opening a saved report can reconcile at most one
completed Statistics tool checkpoint that the draft directly declares, in the
same workflow and project revision. It reruns only the bounded offline method
against its stored parameters and compares the returned fields without storing
or exposing the raw samples in the quality receipt. A comparable mismatch fails
this gate; missing or incompatible checkpoints remain incomplete or not checked.
A match is still marked for human review: it does not verify that the study used
an appropriate method, met its assumptions, or that the manuscript reported the
result correctly. This is a checkpoint calculation check, not a repeat Agent,
provider, or external research request.

A reviewer may explicitly link a standalone draft line such as
`p = 0.025 [stats:step_id]` to its one eligible Statistics dependency. The
quality gate compares it only if the saved result matches its offline replay.
A disagreement beyond the displayed rounding is a warning; a match does
not certify the test, its assumptions or the conclusion. Unbound, quoted,
adjusted, threshold-only and ambiguous declarations are not inferred or
checked. This marker is an internal review annotation, not a bibliography
citation; clean it up as part of final human editorial review.


Local validation covers wrong/stale hashes, paragraph boundaries, duplicate/malformed JSON, isolated prompt content, owner/workflow consent, real SQLite Worker SQL, independent finish verification and lost-response recovery. These are fixtures, not live model or scientific benchmarks. Production workflow, matched real token/quality benchmarks, repair-family skill evaluators and full P0–P7 acceptance remain open until recorded below.


## Live source acceptance on PR 250

Production commit `7bc1d82214ed37c5524e239f7b27d8a03fe05332`, Vercel `dpl_DYVaamnJ12gymiGkzuKFncfwoV6F` and Worker version `083174767263446294e10804afad02c8` were verified before testing. All four PR release workflows passed. The isolated owner workflow `ee7eabc3-3e0f-4b7c-8098-93d59ef2bb71` uses project `e755b0b4-6789-4120-a5be-4ebf5f449930` revision 3, initially with no saved sources.

Sofia's actual Crossref search returned the requested title, DOI `10.1073/pnas.2204781120`, four authors and year 2023. Oliver independently queried that DOI and received matching registry metadata. Kai fetched PMC9992853 through the approved NCBI OAI destination: one complete selected XML text block, 7,470 code points, from twelve blocks; CC BY 4.0. Document SHA256 `dd47e53e7709e132325a9fd349d36c927da37a8843a4f62a4b03e6a4267eef89`. These three steps made zero model calls. Metadata and retrieval are not semantic verification.

The full source block exceeded the existing 6,000-unit model-input contract, so Mia was held before inference. The application did not silently cut source text or retry a provider. This exposed a real missing source-selection path; no drafting or complete factory acceptance is claimed at this checkpoint.

## Exact paragraph context and repair learning increment

The existing model preview can now accept 1–4 explicitly selected whole paragraphs from completed Evidence dependencies. Each selection binds the parent excerpt hash, task, exact Unicode code-point range and derived citation ID. The complete source checkpoint remains unchanged. The compiler sends only those selected paragraphs, preserving every character. A Worker-validated metadata receipt is recorded atomically with preview, bound to the normal fingerprint and recovered from the existing event history after a lost finish. A later review and repair reconstruct the same exact selected excerpts. Foreground approval is required; neither the existing 6,000-unit input ceiling nor output allowances are changed.

Repair experience is replay-validated only when the original scope reconstructs the exact saved revision, its full algorithmic recheck repeats identically, and every selected issue was an explicit lexical failure now absent from a changed, still source-checkable paragraph. Unchanged paragraphs and warnings that disappeared because an excerpt or citation is missing remain candidates, as do semantic/human-review issues. Only compact operational procedure metadata enters existing scoped memory; paper claims and source text are not learned as truths.

The existing Skill Registry additionally evaluates the declarative paragraph-patch method with independent Python and Worker cases: Unicode/CRLF preservation, stale draft refusal, outside-paragraph refusal and duplicate-key refusal. Candidate → validated → owner-approved → active and epoch/expiry/revocation fencing remain unchanged. The method applies only to an existing typed Mia/Emma revision. Its declarative review label cannot grant access to the Review Engine or any tool. Selection through BM25 and use in the exact foreground prompt require the normal explicit skill option. Fixtures prove operational contracts, not scientific or model-quality improvement.

Local checks include real SQLite/Worker recovery of source-paragraph selection and the complete experience/skill lifecycle through the same Gateway with fake inference. Live repaired-draft acceptance and matched real provider token/time/quality comparisons remain pending.

## Later saved-run check · 2026-12-15

The same workflow was reopened read-only: three of five steps had completed.
The registry discovery, DOI check and licensed evidence retrieval persisted.
The later draft attempt used the selected evidence but ended with
`stream_error` after HTTP 200 and before a terminal success signal. There was
no completed draft to review and no repeat provider request. The underlying
failure was not established. [PR #266](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/266)
adds a bounded diagnostic for future attempts; it does not recover this
historical draft or establish a provider-side cause.

Draft, Eva review, targeted revision, human sign-off, export and a matched
live benchmark remain unaccepted for this run. Do not replay the failed
attempt as a new run or reuse its prior approval. An independently scoped,
newly approved trial is a separate receipt.

## Stream verification boundary · 2026-12-16

Gemini SSE accepts a terminal signal only in a frame closed by its blank
line, consistent with the [SSE processing model](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation).
If EOF interrupts a data frame, the app does not extract its text, usage, or
finish reason. It retains only previously decoded visible text as a partial
draft requiring review. Before HTTP response headers, typed DNS, TLS and
timeout failures have distinct diagnostics; raw provider error text is not
exposed. An in-stream error still cannot authorize a fallback or retry.

The new regression tests are offline. They do not establish the cause of the
saved run's earlier in-stream error or constitute a newly approved live test.


### Bibliography and claim scope

The deterministic citation review recognizes explicitly headed English and
Vietnamese bibliography sections, including Iris’s generated **Tài liệu nguồn**.
Entries under these headings cannot satisfy the required citation in the body or
become numeric/factual claim receipts. An equal- or higher-level Markdown heading
ends the section, so appendices can still contain reviewed claims. Unknown or
ambiguous source labels in the bibliography still produce warnings. This check
does not validate bibliography completeness, citation styles, or publisher
metadata. Draft and export bytes are unchanged.

### Read-only recovery of a saved revision

Pausing, cancelling, or expiring a workflow stops new paragraph repair actions;
it does not hide an existing completed quality report or its saved evidence.
The owner can reopen the same revision and explicitly download its
hash-checked Markdown draft. The download is local and does not approve
publication. The app rechecks the owner, workflow and node versions after
reading the quality report and after verifying the file. Read-only views offer
no repair controls; paused, cancelled and expired workflows also reject repair
requests at the gateway before any vault lookup or append. The existing Worker
claim and version checks still govern writes.

Coverage: isolated SQLite/Worker gateway and browser-controller fixtures, not
a new owner-account, physical-device, model or live source test.
