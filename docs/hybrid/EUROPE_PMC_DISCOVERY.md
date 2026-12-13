# Europe PMC query-time discovery

The existing Scientific Search operation accepts `registry: europepmc` through
the authenticated Cloud workspace and the shared Harness. The Scientific Runtime
feature flag, project revision checks, exact public query consent, durable claim
and existing saved-result handling remain in effect. No second orchestration
system, API key, model call, GPU or paid search service is introduced.

One approved query sends one bounded GET to the fixed Europe PMC search API.
`resultType=lite`, JSON and 1–10 records are requested; pagination and URLs in
the response are never followed. Unknown-outcome and rate-limit failures are
returned without retry or fallback. Duplicate DOI records collapse into the
existing DOI-addressed metadata contract; records lacking a usable DOI are
omitted and this limitation appears in the result.

This expands query-time scholarly metadata discovery beyond Crossref and the
optional configured registries. It does not expand the Native Search D1 corpus,
download full text, run OCR, crawl publisher websites, or verify that a source
supports a claim. Metadata stays `registry_metadata_only` through handoff.

Official API documentation:
https://europepmc.org/RestfulWebService

## Validation

- `python -m unittest test_scientific_search -v`: 5 local contract/security tests
  passed. These cover exact public consent, fixed endpoint/query encoding,
  invalid/malicious metadata, response budgets, DOI deduplication, zero results,
  Unicode and no retry/fallback after 429/503. They use controlled responses.
- `python -m unittest test_scientific_runtime test_harness_runtime -q`: 79 local
  regression tests passed against the shared implementation checkpoint.
- Local `scientific_live_smoke.py --registry europepmc` was blocked by restricted
  executor egress and returned 503. This is not a successful live registry test.
- The existing Scientific registry live smoke workflow accepts a reviewed
  `registry=europepmc` manual input so the exact committed implementation can be
  checked on an Internet-enabled CI runner. A CI metadata smoke remains distinct
  from authenticated Production acceptance.

Release acceptance must record the actual commit, deployment and live request
receipt before marking this registry live verified.
