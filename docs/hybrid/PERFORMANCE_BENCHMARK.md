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

## Measured performance batches A–C (89e8de5 baseline)

All comparisons use synthetic local data or a local browser/server fixture.
Timing is a median unless noted; shared-host scheduling may affect absolute
values. These are **not Production latency, provider inference, or billing
claims**. No provider call, active project or private data was involved.

| Batch / fixture | Before | After | What changed |
| --- | ---: | ---: | --- |
| A Search, 20 × 12k characters, 4 terms | 78.81 ms | 22.58 ms | Normalize each 800-character excerpt chunk once |
| A Search, 20 × 12k characters, 23 terms | 427.58 ms | 25.94 ms | Same complete receipt and first-tie ranking |
| A Search, 20 × 100k characters, 23 terms | 4,459.98 ms | 378.91 ms | Stress fixture, byte-equivalent receipt |
| A Memory, 200 Vietnamese notes | 212.054 ms | 72.171 ms | Fold each row once; keep owner/scope/order/TTL |
| A Agent / Cloud common CSS URL | 2 | 1 | Same preload and import version; 4 cold Chromium checks, computed styles equal |
| B Local CSV, 20k × 12 cells (1.89 MB) | 321.377 ms | 204.428 ms | Preserve Decimal precision, first equal extrema and exact output |
| B Exact regression, 10k extreme floats | 98.576 ms | 18.230 ms | Shared dyadic integer scales, exact final rational |
| B Exact regression, 10k extreme integers | 84.104 ms | 13.150 ms | Same exact result |
| B Exact regression, 10k mixed dynamic range | 679.473 ms | 38.327 ms | Same exact result |
| B Browser Hybrid CSV, 15k × 20 (1.88 MB), run 1 | 60.37 ms | 46.06 ms | Row-major scan, all column sums in input order |
| B Browser Hybrid CSV, same fixture, run 2 | 58.56 ms | 41.40 ms | Same exact result |
| C Gateway import, fresh Python process | 753.97 ms | 152.43 ms | Defer LangGraph import into cached compiled_graph |
| C First valid editorial execution | 8.75 ms | 630.71 ms | Cost intentionally deferred; same 12-stage output |

Search compared 5 alternating rounds with identical FTS in-memory rows. Memory
compared 11 alternating pairs; Decimal CSV 9 pairs with fixed extraction
timestamp plus 80 seeded mixed-decimal tables. Exact regression used 9 runs,
169 representative datasets × two methods and direct/public API parity.
Hybrid CSV benchmark runs 12 alternating trials per candidate and checks exact
output; reproducible via:

```sh
node scripts/benchmarks/benchmark_hybrid_csv.mjs
```

CSS only changes preload query values on Agent and Cloud. Common CSS content
is unchanged (25,943 raw bytes); local Chromium at 1366 and 390px fetched two
distinct URLs before and one after on each page. No measured Production byte
or latency savings claimed.

### Batch C: retain SQL and choose language by evidence

A local SQLite 3.55.0 matrix compared 126 fixtures (two owners, 1k/10k/30k
ledger rows per owner; sparse/dense, oldest/recent/uniform saves, timestamp
ties, ANALYZE on/off). All three query shapes produced identical result rows.
Ledger-first was up to 158× faster dense (19.997330→0.126664ms), but up to
80.8× **slower** sparse-old (0.102957→8.319008ms). 44/126 were >5% faster and
36/126 >5% slower. Review-post-limit was also mixed (42 faster, 53 slower).
Therefore retain the existing query and authoritative reconciliation rereads,
do not change D1 schema or force a single plan. Reproduce offline:

```sh
python3 scripts/benchmarks/benchmark_history_density.py
python3 scripts/benchmarks/benchmark_history_density.py --sizes 1000 --ties 3 --iterations 3
```

The fixture uses in-memory SQLite and tracked migration definitions; it never
connects to D1. Real rows_read / latency and saved-task density must be measured
before a later change. No real provider status, consent, quota, owner, lease
or replay logic changed. Keep Python / JavaScript / SQL and the existing
Rust/Tauri shell. These algorithm and loading changes already produce
improvements without adding runtime languages. Rust/PyO3/WASM remains a
conditional independent-kernel experiment, not a blanket migration; measure
actual CPU share, startup, package size, exact parity and end-to-end latency.
The Graphify normalized-cache candidate was deferred (roughly 0.42ms/query
absolute gain in a synthetic index, with additional resident-index cost).

## 20-review language and hot-path audit (baseline `60084fa`)

Twenty independent scoped reviews used the clean main snapshot and its
code-only Graphify graph (7,017 nodes, 16,465 edges). Results are local
synthetic medians; not cumulative, not real AI provider latency, and not
guaranteed on deployed hardware. Preserve exact receipts, Unicode offsets,
statistics, scopes, lease and approval boundaries, public asset and renderer
identity. Existing native C, SQLite, V8 and WebCrypto execute hot primitives;
the project does not acquire a compiler or a new runtime dependency.

| # / area | Evidence before → after | Decision |
| --- | --- | --- |
| 1 Native Search / Worker | FTS on 20 × 100k ASCII: 118.86 → 7.14 ms; simulated Worker HTTP + SQLite: 10.24 → 1.79 ms | Native string path and bounded snippet mapping |
| 2 PDF / OCR / XML | 80-page pypdf 308 → 149 ms PDFium, but whitespace/offsets diverge | Retain strict pypdf; OCR already native |
| 3 exact statistics | Mann–Whitney 3.213 → 0.218 ms DP (C 0.049 ms); paired t-test 6.634 → 2.030 ms; Levene 11.718 → 6.473 ms | Exact algorithm, no C extension |
| 4 Graphify | parse/validate/serialize 103.518 → 29.184 ms; browser search 2.2 ms | Native regex + one validation, keep DOM |
| 5 Local Engine | six exports 1.6–5.6× faster; 64 large checkpoints 14.647 → 0.158 ms claim | C-backed regex/translate, SQLite projection |
| 6 Desktop/Tauri | 8,000 parts: 720.012 → 499.331 ms indexing | Normalize once, keep local WebView |
| 7 Harness | dense 24 tasks 3.572 → 1.651 ms; tiny catalogue gain | Defer low absolute benefit |
| 8 Agent/Cloud forms | timeline CPU saves 0.105 ms, no consistent DOM win | Retain JS and owner-session fences |
| 9 frontend evidence/download/JSON | 120k chars 4.5 → 0.7 ms; 600 KB 38.4 → 3.4 ms browser; 1.89 MB JSON 58.28 → 40.04 ms | Native regex, typed array, keys once |
| 10 Cloudflare skills | 70 skills with 14 KB input: 8.818 → 2.231 ms | V8 JSON once; same SQL and authorization |
| 11 decision routing | 1,500 ASCII chars: 1.961 → 0.106 ms | Native literal C search with Unicode boundaries |
| 12 browser/Search HTML | 950 KB Vietnamese HTML 93.33 → 70.32 ms | Native regex; retain existing parser/network gate |
| 13 build tools | 214 assets 78.13 ms Python vs 78.00 ms custom C | Retain hashlib/path validation |
| 14 gateway | 20 Unicode result records 5.525 → 0.784 ms | Native regex; same digest and permissions |
| 15 evidence/quality | packet 5.174 → 1.000 ms; citations 1.469 → 0.165 ms; quality 18.807 → 8.182 ms | Native regex and binary search |
| 16 AI streaming | 6,000 SSE events 124.195 → 28.421 ms | Join text only when needed, exact progress |
| 17 package / archive | SHA256 64 MiB 49.53 vs 51.66 ms CLI; streaming upload memory prototype 64 → 2 MiB | Retain; streaming upload needs dedicated protocol tests |
| 18 3D protected | Node libzstd 37.91 ms vs JS 213.88 ms, unsupported in tested Chromium browser | No changes to pinned renderer/Start/Eva/12 agents |
| 19 reviewed corpus | 8 × 12 KB ASCII preparation 15.01 → 1.34 ms; enforced network pacing dominates | Defer offline-only tiny absolute win |
| 20 independent architecture | full structured HTML C FFI slowed 24–39%, despite faster dense raw text | Reject deployment of custom native shim |

The C lab benchmark (`python scripts/benchmarks/benchmark_native_text.py`
on Linux with a C compiler) compiles only in a temporary directory, verifies
Unicode and complete extraction output parity and includes encoding, allocation,
FFI, decoding and extraction cost. Neither the C source nor compiler is a
production dependency. Rust/Go tooling was unavailable for an honest local
benchmark; no projected language speed-up is reported. Existing SQLite SQL
projection and CPython/V8 native kernels are the selected practical boundary.

The committed lab reproduced full parity. For its 950 KB structured fixtures,
native regex vs custom C+FFI was 145.952 vs 186.680 ms (ASCII) and 126.111 vs
162.892 ms (Vietnamese); dense text alone was 11.692 vs 5.178 ms and 13.027 vs
9.219 ms respectively. This reversal is why the custom C kernel remains a
benchmark rather than a production dependency.
