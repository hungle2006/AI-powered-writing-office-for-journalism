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

## OA primary text intake (candidate, separate flag)

The existing Evidence operation now accepts an exact approved `pmcid` (for
example `PMC9992853`), `section_start` (1–100), `section_count` (1–4) and optional
`expected_document_sha256`. `OFFICE_SCIENTIFIC_OA_FULLTEXT_ENABLED=1` is separately
required; it defaults off. This is the same Scientific Runtime, Tool Registry,
Harness durable claim and Cloud project revision path, not another crawler.

The only outbound request is the documented Europe PMC fullTextXML API under the
same fixed REST origin as metadata search. There is no redirect, proxy, key,
provider fallback or automatic retry. No URL from the article is followed.
Only an explicit CC BY 2.0/2.5/3.0/4.0 or CC0 1.0 URI on the article license is
accepted; unsupported, absent or conflicting licenses require manual review.
The returned PMCID must match the approved identifier. Author attribution and
license remain in the receipt and explicitly imported project source.

XML is limited to 2 MB, UTF-8, 50,000 elements and bounded traversal depth. Entity
declarations and internal DTD subsets are rejected; a standard flat JATS article
DTD declaration is removed without fetching it. The complete supported main
article text (title, abstract, body, tables as text, back matter/references) is
normalized and hashed before selecting contiguous blocks. No middle or tail is
silently discarded. Oversized documents or selected receipts are held with an
explicit error. Figures, external supplements and publisher pages are not
retrieved. Table structure is represented as rows/cells, not scientifically
validated values; complex mathematics and graphics still require original review.

Receipts contain raw XML and normalized-document SHA256, source/retrieval URLs,
license, author attribution, timestamp and exact block offsets. Subsequent block
requests may bind the expected document hash to detect changed source text.
XML page numbers are `null`; offsets are not presented as PDF page references.
The Cloud controls can explicitly add selected text plus attribution into the
existing source draft; the owner still saves a project revision before Agent use.
This neither verifies claims nor automatically dispatches an AI task. Long direct
model handoffs remain subject to the existing exact-context budget; use saved
project retrieval to select relevant excerpts rather than silently truncating.

The example is an education/computational methods article. No biological protocol
or hazardous-topic example is needed for this intake acceptance.

Official API and reuse documentation:
https://europepmc.org/RestfulWebService and https://europepmc.org/Copyright.

Status: **IMPLEMENTED_NOT_VERIFIED** for live Production OA retrieval. Controlled
XML, transport, license, consent, version/hash, partitioning, imported-source and
real SQLite/Worker claim tests are distinct from a successful upstream response.
Keep the flag off until an actual lawful source receipt is observed on the exact
deployment. The upstream unavailability seen on metadata does not authorize a
publisher fallback or automatic replay.
