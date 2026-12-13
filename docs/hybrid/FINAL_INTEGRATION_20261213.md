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
