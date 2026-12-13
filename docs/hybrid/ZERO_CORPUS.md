# Zero Corpus live search

Cloud has a separate Live Search mode; existing reviewed index stays available
for historical receipts. Search requests are owner-only and require the
exact public query and displayed providers. Results exist only in the response
and browser view; there is no D1 write, persistent cache, AI call, automatic
URL read, or follow-up. Search metadata is never promoted to evidence.

Enable only after CI and real owner acceptance:
- OFFICE_LIVE_SEARCH_ENABLED=1
- existing OFFICE_SEARCH_OWNERS allowlist
- optional OFFICE_LIVE_MARGINALIA_NONCOMMERCIAL=1 for public key personal testing (shared quota; no paid key)
- optional OFFICE_LIVE_SEARXNG_FREE_CONFIRMED=1 and OFFICE_LIVE_SEARXNG_ORIGIN=https://your-reviewed-host
  (self-hosted JSON-enabled instance; review upstream access policies and host cost; do not use random public instances).

Crossref, Europe PMC and Vietnamese Wikipedia require no new API key. SearXNG
search API: https://docs.searxng.org/dev/search_api.html .
Marginalia public-key license and limits: https://about.marginalia-search.com/article/api/ .
Failures are returned per provider. No retries or hidden fallback.

Separate acceptance still needed: actual SearXNG hosting; OpenAlex and other
optional providers under verified Free Only policy; Playwright/Crawl4AI with
isolated egress, robots and cache disabled; Common Crawl URL archive lookup;
owner-approved full text read, evidence handoff and Harness integration. The
existing Scientific full-text and PDF/OCR tools remain available. Never use a
search snippet or registry title as claim evidence. No legacy data is deleted.

## Additional source read and keyless OpenAlex

OFFICE_LIVE_OPENALEX_KEYLESS=1 opts into the shared anonymous budget only; no key or prepaid usage. An explicit second consent accepts a wiki:pageid or pmc:PMC identifier, never an arbitrary URL. Wikipedia returns an attributed introductory excerpt; PMC uses the existing separately gated OA license-checked engine. Neither stores a document. Browser rendering and SearXNG hosting still require isolated live acceptance.
