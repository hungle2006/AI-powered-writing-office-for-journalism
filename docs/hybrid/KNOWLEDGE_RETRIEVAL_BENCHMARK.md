# Knowledge relevance and abstention

## V5: exact unsigned integers too

V4 required a complete literal only for signed or compound numbers in the
query. V5 extends that check to standalone unsigned integers. A query for
`12` does not accept the digit fragment in `−12`, `+12`, `12,5`,
`12/24` or `12.000`. If a passage also contains a separate literal
`12`, it can still be returned as a candidate: this is not claim alignment.
The policy does not equate numeric spellings, infer units, or parse every
date, range or thousands separator. Stored sources and receipt coordinates
are unchanged.

In five paired regression cases, V4 returned a distractor alongside the
labeled passage; V5 kept the labeled passage only and returned no hit for
the distractor alone. The existing 20 authored bilingual cases had unchanged
retrieval counts: 16/16 answerable queries hit Top 1, with three distractors
in the combined Top 3 and 0/4 no-answer queries returning hits. These results
are fixture evidence, not live research accuracy. In one 40-sample local
CPU run V4→V5 P50 was 11.711→13.558 ms and P95 17.408→23.768 ms; do not
claim a speedup from this precision fix.

```sh
git show 00701903f2730d9517b315b0014082c28acc3752:web/vercel-office/scientific_knowledge.py > /tmp/office-knowledge-v4.py
python web/vercel-office/benchmark_knowledge_quality.py --baseline /tmp/office-knowledge-v4.py
python -m unittest discover -s web/vercel-office -p test_scientific_knowledge.py
```

## V4: exact signed and compound numerals

V4 keeps the v3 lexical ranking for eligible passages. A standalone signed
number or numeral with internal decimal/grouping separators in a query must
also appear as one complete literal within the same passage. Reordered digits,
opposite signs and longer numerals are not substitutes. This gate does not
normalize punctuation across locales, convert units, or resolve ambiguous
number formats; it can abstain when the same number is written differently.

Five authored cases cover negative and explicit positive signs, a reordered
decimal, a decimal-comma spelling, and a longer grouped value. In each case
v3 returned the distractor and the exact passage; v4 returns only the exact
passage and abstains if only the distractor is present. Returned offsets and
hashes are tested against the original source. These are fixtures, not live
accuracy or latency measurements.

## V3 benchmark

The candidate changes the deployed Knowledge algorithm from `office.knowledge-passage-bm25.v2` to v3. The exact comparison baseline is `ab849a6` (which includes the original eight-case fixture below). This is local verification of the production Python module, not authenticated Production acceptance.

V3 requires at least 85% coverage of the query's content features and every explicit numeric query feature. It removes functional words, adds a small inspectable set of bilingual lexical aliases, and abstains when a passage only reports unavailable measurements unless the query explicitly asks for absence. Directional increases/decreases and urban qualifiers remain distinct. Source IDs, Unicode offsets, full-source hashes and evidence IDs still refer to the unchanged authorized source text. The existing project/source filter runs before retrieval; there is no fallback to excluded sources or memory.

These are conservative lexical heuristics, not semantic embeddings, fact verification or calibrated answer probabilities. The threshold can reject a relevant paraphrase outside the small alias vocabulary. Absence wording is recognized in limited Vietnamese/English forms; an empty result means no passage met this retrieval policy, not proof that the requested fact does not exist.

Run from the repository root:

```sh
python -m unittest discover -s web/vercel-office -p test_scientific_knowledge.py -v
python web/vercel-office/benchmark_knowledge_quality.py
git show ab849a6:web/vercel-office/scientific_knowledge.py > /tmp/office-knowledge-v2.py
python web/vercel-office/benchmark_knowledge_quality.py --baseline /tmp/office-knowledge-v2.py
```

## Historical eight-case fixture, paired rerun

All original labels are retained. Seven cases have one authored relevant excerpt; one has no answer despite shared terms. Counts are deliberately small and must not be extrapolated to research accuracy.

| Metric | V2 baseline | V3 candidate |
| --- | ---: | ---: |
| Answerable queries with a relevant Top 1 excerpt | 6/7 | 7/7 |
| Relevant / returned passages at Top 1 | 6/8 | 7/7 |
| Answerable queries with a relevant Top 3 excerpt | 7/7 | 7/7 |
| Relevant / returned passages at Top 3 | 7/15 | 7/10 |
| Unanswerable queries returning a candidate | 1/1 | 0/1 |

Three distractors still pass: bus-route awareness versus bus use, planned versus actual park area, and a sampling frame versus the surveyed parcels. Their topical lexical overlap remains high. Do not mark them as supported evidence or claim complete semantic retrieval.

## Additional twelve authored bilingual cases

The separate cases cover English/Vietnamese queries, limited cross-language aliases, explicit absence requests, missing measurements, wrong rivers/analytes/years, weekday/weekend and a negative clinical outcome that remains valid evidence. They were authored during this change and are not an independent external evaluation dataset.

| Metric | V2 baseline | V3 candidate |
| --- | ---: | ---: |
| Answerable queries with a relevant Top 1 excerpt | 7/9 | 9/9 |
| Relevant / returned passages at Top 1 | 7/12 | 9/9 |
| Answerable queries with a relevant Top 3 excerpt | 9/9 | 9/9 |
| Relevant / returned passages at Top 3 | 9/21 | 9/9 |
| Unanswerable queries returning a candidate | 3/3 | 0/3 |

Regression tests also cover long Unicode documents, source receipts, wrong project/source exclusions, exact query coverage, change-direction preservation and a positive measurement beside an unrelated missing metric. No model, network retrieval, owner data, migration or paid resource is involved.

## Local latency tradeoff

A paired 40-sample run alternated v2/v3 over the same 46,908-character synthetic corpus. One observed run measured v2 P50 12.113 ms / P95 15.556 ms and v3 P50 14.328 ms / P95 18.218 ms. These noisy host CPU timings show the cost of additional relevance checks; they do not demonstrate a speedup, live latency or a service SLA. The benchmark command reproduces the comparison and prints its own timings.

## Earlier checkpoint

# Knowledge retrieval quality fixture

Run from the repository root:

```sh
python web/vercel-office/benchmark_knowledge_quality.py
```

The baseline is `49a7769139a191707bd2a3f59661d38d2c4de086` (Production READY). The benchmark exercises the same Python module locally, not the deployed endpoint. It uses eight authored cases, seven with exactly one labeled answer. Cases cover Vietnamese accents, dates, units, percentage points, denominator, a paraphrase, and a query with no answer despite shared terms. Exact source slices and SHA-256 are validated for all hits.

| Cutoff | Queries with a complete relevant excerpt / answerable queries | Relevant / returned passages |
| --- | ---: | ---: |
| 1 | 6/7 | 6/8 |
| 3 | 7/7 | 7/15 |

The paraphrase ranks second; the no-answer query returns one near match. A hit is a candidate, not evidence that answers the query. Broader retrieval quality, abstention, semantic relevance, live latency, and cross-device memory are not certified by this fixture. No model, network, owner data, migration, or runtime change is involved.

## V6: explicitly written rates

V6 rejects a passage when an explicit percent or percentage-point query lacks
the same exact numeral and adjacent unit inside the returned excerpt. It
recognizes a limited set of English and Vietnamese spellings; it does not
convert units, change lexical weighting, or validate the denominator or claim.
The original passage, offsets, and source digest are unchanged.

Comparison against v5 at `4d2ec7c`: eleven regression assertions reproduced
misadmission (wrong unit, a unit attached to a different numeral, or a clipped
passage). Existing authored benchmarks remained 16/16 answerable queries with
the intended complete excerpt at Top 1 and 0/4 unanswerable queries returning
hits. These are local fixture results, not production research acceptance.

### v12: exact exponent notation (local regression)

At baseline `c11858d`, a query for `1e-6` could admit a passage containing
separate tokens `1e` and `6` with no such value. v12 requires the exact
contiguous e/E literal, including spelling and signs. Existing unit and
range guards still apply. It does not convert values, support other
superscript notations, or turn a lexical match into claim verification.

Synthetic comparison: 480 exact positive receipts passed with original
offsets and source hashes. All 480 split-token controls were rejected
(400 had matched on v11). 240 ordinary non-exponent outputs were
byte-identical before and after. No external requests or AI calls for
this comparison. This is not an authenticated Production quality score.
