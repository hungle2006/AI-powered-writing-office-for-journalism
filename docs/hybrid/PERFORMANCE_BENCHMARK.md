# Harness performance baseline and reproducible measurements

These are controlled comparisons. They do not measure production provider inference or promise a whole-app speedup. Model, prompt policy, output allowance, exact preview/consent, owner isolation, durable claims and two-slot maximum are unchanged. The application does not auto-start new external effects or replay uncertain requests.

| Component / fixture | Before | After | Equal function |
| --- | ---: | ---: | --- |
| Browser bootstrap, four Chromium viewports with fixed 80 ms read delays, median | 833 ms | 221.5 ms | Same number of independently authorized reads; no execution |
| Scheduler, synthetic mixed 8-node DAG, two slots | 6 rounds | 4 rounds | Same tasks, dependency conditions and explicit priorities |
| Scheduler, wholly serial or wholly independent fixtures | 4 / 2 rounds | 4 / 2 rounds | No change expected |
| SQLite simulated D1 overview adapter transfer | 1,072,820 B | 9,499 B | Same returned overview object, 1 SQL adapter call |
| SQLite simulated D1 two-node recovery | 5 calls / 2,168,284 B | 3 calls / 1,087,304 B | Same returned checkpoint; outcome-unknown fencing preserved |
| Descriptive statistics (500 values, 400 paired local samples), warm result cache | 0.550 ms P50 / 0.637 ms P95 | 0.170 ms P50 / 0.218 ms P95 | Same result in all 400 samples, zero model calls |

SQLite fixture overview local P50/P95: 5.067/7.415 ms → 0.490/0.755 ms. Two-node recovery local P50/P95: 7.074/10.956 ms → 3.782/11.784 ms. The recovery tail got slower in that particular run; do not claim a P95 gain. The measured adapter bytes are **not** response bytes to the browser or billed D1 reads. The browser fixture and the DAG simulation are also not live ttfb, TTFT or end-to-end data.

## Reproduce

- `node scripts/benchmark_harness_schedule.mjs`
- `node scripts/benchmark_harness_d1.mjs /path/to/baseline/backend/cloudflare/workflow-runtime.mjs` (baseline `070618664759ce029b9d37d24d962fb77cbf8ad5`; Node with SQLite support)
- `python scripts/benchmarks/benchmark_harness_performance.py`
- `node desktop/test_harness_browser.mjs` (see delayed-reading and active polling fixtures)

The authenticated API emits request-local monotonic `Server-Timing` for request wall time, bridge round trips, plan and context preparation, offline algorithm, model gateway round trip, and checkpoint write round trip. Bridge time is network plus Worker/D1 and cannot isolate provider or D1 compute. Parallel spans are cumulative per category and can exceed request wall time. Metrics are not stored in prompts, fingerprints, history or checkpoints. Existing provider-reported usage is not re-estimated. No TTFT is fabricated for non-streamed responses.
Harness model requests additionally report `h_quota_reserve` (ledger reservation round trip),
`h_provider_adapter` (provider adapter wall time, including transport, parsing and in-stream progress
callbacks), and `h_provider_ledger` (terminal provider receipt write round trip).
These nested spans are attribution, not additive to `h_model_roundtrip`, and are not isolated
inference, queue-wait, or browser first-render measurements. Preview, rejected payloads and offline
statistics do not report provider spans. No production percentile is inferred from these headers.


The optional warm-instance cache applies only to pure Statistics checkpoints after the same durable claim: scope includes owner, project/revision, project hash, schema, and exact parameters. It is bounded to 64 entries, expires after two minutes, does not bypass consent or claims, and is not a durable or shared model cache. No billing, GPU, or paid caching is involved.

## Release boundary

This release covers ready-task ordering, independent bootstrap reads, focused visible polling, request profiling, a deterministic statistics cache, and equivalent D1 projection/batching. It does not implement per-provider token/quota adaptive scheduling, P1-B background execution, streaming/TTFT, a new HTTP transport, or benchmarks of live P50/P95 across models. Do not infer provider inference acceleration or 1.5–3× Production speed from the controlled fixtures.

### Transport maintenance follow-up
Loopback HTTP/1.1 verifies two complete same-host responses use one socket; an expired or different-host lease uses a new socket; exactly one request was received for each failed/truncated POST. This checks correctness and connection count, not measured Production TLS latency. Gemini upstream first usable SSE text can be measured request-locally, independently of completion and browser paint. See [MAINTENANCE_RUNBOOK.md](MAINTENANCE_RUNBOOK.md).

### Local Knowledge Engine: bounded BM25 top ten

Same BM25 policy, rounded score, tie order, source ID, evidence hash and exact
Unicode excerpt coordinates in 140 paired seeded comparisons against
`ba24d95f33e91eac44a382e4b38abb66c1433345`. Nonmatching passages still
contribute to corpus statistics; hashes and result objects are built only for
returned hits. No change to model calls, payloads, retrieval scope or storage.

| Local fixture (12 sources × 42 passages; 60 paired runs) | Before | After |
| --- | ---: | ---: |
| Sparse hits, P50 / P95 | 13.241 / 14.887 ms | 11.719 / 14.046 ms |
| Dense hits, P50 / P95 | 13.195 / 14.822 ms | 11.791 / 12.785 ms |
| Sparse hits, peak traced Python allocations | 947,158 B | 172,315 B |
| Dense hits, peak traced Python allocations | 955,012 B | 192,562 B |

These are synthetic, local retrieval measurements, not browser latency, D1
reads, inference speed or a Production-wide improvement. The script times
without tracing and measures memory separately:

```sh
git show ba24d95f33e91eac44a382e4b38abb66c1433345:web/vercel-office/scientific_knowledge.py > /tmp/office-bm25-before.py
python scripts/benchmarks/benchmark_knowledge_passages.py /tmp/office-bm25-before.py
```


### Background approval-to-claim timing

`approved_queue_wait_seconds` is attached to a successful background claim event only. It
subtracts the immutable exact approval receipt time from the timestamp used by the atomic
claim, in whole-second precision. It includes waiting for an eligible scheduler tick and
any delay until successful claim; it excludes time before approval (including draft and
approval review), and time after claim (including algorithm execution and checkpoint).
The existing version/revision/expiry/owner guard is unchanged. The metric uses one indexed
receipt lookup in the same write statement, with no extra D1 round trip. Repeated approval
does not reset the origin. Manual, historical, expired, and rejected claims do not gain a
sample. This is not browser latency, inference, or a percentile estimate. The new field is
not assumed to exist in previously recorded Production receipts.

[PR #104](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/104) recorded one live Production sample (commit `05cf690`): exact approval 03:20:27 UTC, claim 03:25:09 UTC, and saved result 03:25:10 UTC on December 13, 2026. The new field matched the 282-second difference; the claim-to-checkpoint timestamp difference was 1 second. The single approved offline Statistics step ran once after its app tab closed, returned mean 4 and used zero AI tokens. No percentile, speedup or SLA is inferred. This metric excludes expired, failed-admission and never-claimed grants; track those separately before making reliability claims.

### Local Eva review: bound numeric context search

Explicit population, sample-size and denominator cues now stop at the existing
clause window plus only the characters needed for boundary checks. This avoids
scanning the rest of each excerpt for every number. An out-of-window decimal,
ratio, more digits or a population modifier cannot turn a partial match into
a valid cue. The review policy, evidence hashes, offsets and warning order are
unchanged. The existing bilingual gold check still matches 41/42 cases; its
one documented false positive is unchanged.

| Synthetic local fixture, 12 excerpts / 24 draft lines | Before P50 / P95 | After P50 / P95 |
| --- | ---: | ---: |
| No labelled cues, 2,799 characters per excerpt | 133.240 / 148.115 ms | 21.635 / 23.286 ms |
| Frequent bilingual cues, 7,421 characters per excerpt | 79.836 / 129.114 ms | 67.122 / 111.304 ms |

Each row uses 40 paired and alternating runs on the same local Python
environment. Complete serialized citation, numeric and claim reports were
byte-identical to baseline, including the comparison's warm-ups. Unit tests
add 3,200 seeded window comparisons and explicit boundary fixtures. These are
local synthetic measurements, not Vercel latency, provider performance,
token savings or an estimate for the whole workflow.

~~~sh
git show 3ebed1b6bef713a6b9b153566c16448b7d9ee0dd:web/vercel-office/scientific_numeric_context.py > /tmp/office-cues-before.py
python scripts/benchmarks/benchmark_numeric_review_windows.py /tmp/office-cues-before.py
~~~

### Planning and decision attribution

For Harness plan responses, `h_plan` now covers local plan construction
rather than the full authenticated dispatch. A plan that calls the existing
decision service also reports `h_decision_roundtrip` separately. That span
may include the decision gateway's own authentication, storage and provider
work; it is not a measure of model inference. `h_request` still covers
request dispatch after JSON parsing, not browser paint or HTTP upload.

A loopback HTTP fixture with an injected monotonic clock separates 25 ms of
initial session lookup from 3 ms of assisted or tool-advice planning. The
ordinary plan also accounts for a separate 65 ms mocked decision round trip.
These are injected attribution checks, not measured latency improvements.
Plan payloads, approval gates and provider behavior do not change.

## Agent and Harness startup/read latency

Compared with the tested #456 source (the parent of this optimization), a
local Chromium fixture ran three paired repetitions with a fixed **120 ms**
delay per owner-scoped API response. No real credentials, provider calls,
Production requests or mutations were used.

| Measurement (median across the 3 pairs) | Before | After |
| --- | ---: | ---: |
| Agent cold-page JS modules requested | 6 | 4 |
| Agent initial JS, raw source bytes | 84,487 | 46,311 |
| Agent five read requests, elapsed fixture wall time | 636 ms | 508 ms |
| Harness current-checkpoint refresh, elapsed fixture wall time | 245 ms | 121 ms |

The optional Agent multi-agent panel loads its module on first open and uses
the same shared task module as Agent. Overview and saved history overlap only
after session/AI-status verification; legacy history remains behind its
existing saved-history gate. A denied response hides the workspace, and late
reads cannot restore it. Harness detail/list overlap after the preceding
operation; the exact approval and execution steps remain serial.

Run the correctness/performance fixture from the repository (with a supported
Edge or Chromium executable):

```sh
node desktop/test_agent_performance_browser.mjs
# Optional paired comparison; point to the checked-out prior public directory.
OFFICE_BASELINE_PUBLIC=/path/to/baseline/web/vercel-office/public node desktop/test_agent_performance_browser.mjs
```

Set `OFFICE_CHROMIUM_PATH` for a specific executable. These are synthetic
fixture timings and raw JS byte counts, not Production transfer sizes,
physical GPU benchmarks, or provider inference latency guarantees.
