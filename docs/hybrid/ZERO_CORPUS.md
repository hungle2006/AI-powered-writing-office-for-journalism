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

## Release checks and evidence boundaries

`Zero Corpus live discovery smoke` runs the real keyless Python adapters on
GitHub's runner for three fixed public topics, with no provider credential,
AI or database. It reports counts and per-provider failures, and attempts
one independently selected public source read with a hash-only receipt.
The smoke does not publish a report or persist any full document, and its
success is not evidence of Vercel egress or of owner-login acceptance.

Enable on Production only after verifying the owner session, exact consent,
live provider outcomes, a real source receipt and no persistent storage.
Keep paid or separately hosted providers off by default. No Web Browser,
Common Crawl or extra provider is claimed to be available by this smoke.

## Stateless URL and archive reads

The Cloud read box accepts web:https://… (static HTTPS; opt-in
OFFICE_LIVE_WEB_READ_ENABLED=1), archive:https://… (latest Common Crawl
CDX index exact-URL lookup, metadata only), and oa:DOI (Unpaywall lookup,
requires an explicitly configured contact OFFICE_LIVE_UNPAYWALL_CONTACT).
No archive or OA candidate is automatically fetched. The web reader stops
on robots denial, complex rules, access challenge, unsupported media or
dynamic/empty content. It uses pinned DNS, bounded responses and no redirect.
No full page or archive is stored. A human must review rights and excerpts.
SearXNG self-host and the isolated local rendering toolkit are separate;
do not claim public cloud browser acceptance without an actual deployment.

### Static source robots policy

The static HTTPS reader respects the most specific literal rule and combines
matching groups for its crawler identity. Equally specific allow rules take
precedence. An unsupported pattern, encoding, access challenge, rate limit or
long crawl delay stops the read rather than switching routes. There is no
automatic retry or browser fallback. This is a conservative subset of
[RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html), not a general crawler.

### Optional DOAJ discovery

`OFFICE_LIVE_DOAJ_ENABLED=1` adds DOAJ to the exact Live Search provider list.
The user must approve the revised list and their public query. The adapter
reuses the Scientific Search title query and DOI validation; it requests only
one bounded page of public metadata without a key, never reads the article
automatically, and merges exact DOI duplicates with other sources. This is
separate from the existing Scientific Engine DOAJ control and does not
configure a premium account. See [DOAJ metadata terms](https://doaj.org/terms/).

### Open Access follow-up

When an operator has configured the contact required by Unpaywall, an approved
DOI lookup returns reported license/version metadata and may offer an HTTPS
landing-page code for a **separate** approval. The lookup never fetches the
landing page or PDF, never promotes metadata to evidence, and does not infer
a reuse license when the provider has no recognized value. A PDF-only record
does not become an HTML read target. See [Unpaywall's response contract](https://unpaywall.org/data-format).

### Common Crawl capture selection

An exact URL lookup inspects at most 20 rows of one bounded index response.
It reports distinct, valid capture times and can identify the newest unambiguous
HTML/text candidate in that sample. Candidate selection checks the collection
path, digest, offset and compressed size before considering a pointer. The
receipt exposes neither the storage path nor byte range. It stays
`lookup_only_not_evidence`; no WARC, archive fallback, model, or cache is used.
See the [Common Crawl CDXJ contract](https://www.commoncrawl.org/cdxj-index).

Exact WARC reads are off by default. They require an exact partial response from the Common Crawl data host,
cap compressed and decoded size, and verify capture URL/time and payload
digest for one complete supported response. The route is available only if the
operator enables both static reading and WARC and lists the exact reviewed URLs
(one path per line in `OFFICE_LIVE_WARC_REVIEWED_URLS`). An owner must then approve
the precise `warc:COLLECTION:UTC_TIMESTAMP:URL` separately. The current original
page must be publicly readable under its robots rules before the CDXJ date
lookup or archive request. No archive fallback, corpus or automatic retry.

### Cancelling a private-runner job

A signed-in owner who still has the signed job ticket may confirm cancellation
separately from dispatch. This calls GitHub's normal cancellation endpoint on
the verified run, never force-cancel. An HTTP 202 means the request was accepted,
not that the job stopped. The tab keeps its ticket and prevents another cancel
after an uncertain result; use **Lấy kết quả job** to read the final state.
Cancellation does not need a new permission beyond the existing private
repository's Actions write permission. It is not an automatic network retry.

The **Common Crawl published WARC sample** workflow tests the exact public
documentation sample with one request, no retry, and no private input, response
body in logs or saved artifact. A green test verifies only that sample and
transport/decoder combination; it does not enable or verify archive reading
from the website.
