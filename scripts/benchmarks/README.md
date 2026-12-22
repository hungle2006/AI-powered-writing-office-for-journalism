# Offline benchmarks

Run these commands with Python from the repository root. Inputs are synthetic,
and the scripts import the current checkout's `web/vercel-office` modules without
deploying them, invoking a provider, or changing saved data.

| Script | Comparison |
| --- | --- |
| `benchmark_harness_context.py` | UTF-8 size of model context projections |
| `benchmark_harness_performance.py` | Bounded statistics with and without a cache |
| `benchmark_knowledge_passages.py <baseline.py>` | Deterministic passage retrieval against a local baseline module |
| `benchmark_numeric_review_windows.py <baseline.py>` | Serialized numeric-review parity and local timing against a baseline module |
| `benchmark_scoped_review.py` | Scoped vs. double analysis of synthetic drafts |

Use trusted baseline files: the comparison scripts import the supplied module as
Python code. See [performance methodology](../../docs/hybrid/PERFORMANCE_BENCHMARK.md)
and [token estimates](../../docs/hybrid/TOKEN_BENCHMARK.md). The knowledge-quality
benchmark and numeric-review gold evaluator stay under `web/vercel-office`
because existing regression tests import their functions.
