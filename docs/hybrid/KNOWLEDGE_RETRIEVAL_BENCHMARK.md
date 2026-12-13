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
