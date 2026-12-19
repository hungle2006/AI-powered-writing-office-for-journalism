# Explicit numeric-context review checkpoint — 2026-12-13

Status: **PARTIAL** for P3. Local contract verification only; not authenticated
Production acceptance or full semantic/scientific verification.

The existing review now compares additional explicit cues attached to the same
numeric literal in its existing short clause window:

- Labelled population (`population: adults`, `đối tượng: trẻ em`). Only a small
  named vocabulary is recognized; conditions such as age ranges are not removed.
- Sample size (`n=100`, `sample size: 100`, `cỡ mẫu=100`) associated with a nearby
  outcome value, rather than only treating `n` as the quantity being compared.
- A labelled denominator (`denominator=100`, `mẫu số: 100`), distinct from sample
  size. No ratio parsing, percentage conversion or implicit denominator inference.

Both excerpts must have one unambiguous explicit cue in the local clause before
comparison. Missing, conflicting, distant and unrecognized cues establish no
equivalence. These warnings keep `numeric_context_requires_review`; they never
establish scientific support or automatic contradiction. Witnesses include the
literal cue labels with source offsets and SHA256. Existing human review remains.

## Fixed gold evaluation

The fixed dataset is `web/vercel-office/testdata/numeric_context_gold.json`.
Expected labels are authored separately from the runtime parser and checked
against the synthetic excerpts' wording. The 42 cases include Vietnamese and
English, aliases, missing/ambiguous cues, clause boundaries, unknown conditions,
three simultaneous mismatches, and prior unit/year/date/statistical checks.

Run:

```sh
python web/vercel-office/evaluate_numeric_review.py
python -m unittest discover -s web/vercel-office -p test_scientific_numeric_context.py -v
```

Measured local result: **TP 19, FP 1, FN 0, TN 22; precision 0.95, recall 1.0**
for binary warning presence; **41/42 exact warning sets**. Full output with dataset
SHA256 is in `P3_NUMERIC_CONTEXT_GOLD.json`.

The known false positive is retained in the expected dataset: `20 out of 100
participants, response 20%` compared with `20 out of 200 participants, response
20%`. The preexisting conservative repeated-value policy also compares the bare
count `20` with `20%` and raises a missing-percent-unit warning. The benchmark
does not relabel that expectation to claim a perfect score. Resolving it reliably
needs stronger local quantity attribution; no semantic conclusion is drawn.

These are developer-authored synthetic fixtures, not an externally or blindly
expert-annotated literature corpus. The metrics do not measure scientific truth,
population equivalence, causal reasoning, semantic contradiction, confidence
interval/effect-size understanding or general research accuracy. Independent
expert Gold annotation and live P3 acceptance remain open.

## Validation and constraints

- 96 combined scientific, claim, new numeric-context and Harness Python tests
  passed locally; 7 checkpoint-review UI tests passed.
- The new gold tests are included in existing Safety CI; public asset manifest
  is updated for the three new Vietnamese warning labels.
- No provider calls, billing changes, new consent scopes or model changes.
- Existing role-context projection remains fail-closed on unknown reviewer-only
  details. Stored source text, claims and original result provenance are retained.

## Exact e/E notation regression

Baseline `9fd8fbd` could mistake the exponent digits in `p < 1e-6` for
standalone evidence such as a source's count of 6. The review tokenizer
now keeps the entire written value and its adjacent comparator. It does
not normalize letter case, signs, equivalent numeric spellings,
superscript notation, or units.

In a separate synthetic comparison, 960 exponent receipts retained exact
draft/source spans and source hashes, and a comparator disagreement was
reported in each. 960 count-only decoys were rejected as matches
(720 had matched an exponent fragment before). 240 non-exponent trace
and citation-audit pairs were byte-identical. The 42-case gold set above
was unchanged. None of these results is an authenticated Production
acceptance or a determination of statistical or semantic validity.

### Formatted count prefixes

A labelled sample size or denominator followed by a split number (for example,
`1 000`), a spaced fraction (`1 / 200`), or a percent or per-mille sign
cannot provide an exact integer cue. Eva no longer treats that prefix as a
sample size of one when comparing an adjacent outcome. This is conservative
abstention for those context fields, not a parser for formatted counts or full
claim verification. Whole, unambiguous cues, original source offsets/hashes,
and the 42-case historical warning-set report are unchanged.

Local paired fixtures: 300 formatted-prefix comparisons removed the false
context warning while preserving the cited witness and SHA-256. All 200
ordinary comparisons kept the full serialized review unchanged. These
author-written fixtures do not establish real-world accuracy or authenticate
a result on the owner's project.
