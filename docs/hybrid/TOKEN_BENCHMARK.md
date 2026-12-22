# P1-A+ deterministic benchmark

Run `python scripts/benchmarks/benchmark_harness_context.py` for UTF-8 sizes. The optional `--estimate-tokens` run uses tiktoken 0.12.0 and o200k_base as an **offline proxy**; it is not Gemini's tokenizer. The test uses synthetic Vietnamese fixtures, invokes no model, and asserts exact excerpts and allowed citation IDs are unchanged. It measures the **whole task message**, with the same task preamble and citation instructions in both cases. Model-specific framing and system prompts are excluded and would reduce relative savings. The comparator is the already optimized P1-A Native Search projection deployed at the baseline, not the larger internal checkpoint.

| Fixture | Task message bytes, baseline → compact | Offline token estimate, baseline → compact |
| --- | ---: | ---: |
| Short, one excerpt | 1,315 → 1,097 | 286 → 241 (−15.7%) |
| Longer, two excerpts | 3,875 → 3,657 | 1,046 → 1,001 (−4.3%) |
| Two excerpts, five bit-identical memories | 2,706 → 1,647 | 667 → 403 (−39.6%) |

The app reports UTF-8 byte counts separately from provider-reported prompt and completion tokens on new candidate checkpoints. It does not estimate billing from bytes. A subsequent same-provider comparison is necessary to claim real savings or output parity. No 40–70% guarantee, quality-equivalence claim, or undocumented model call is inferred from this benchmark.
