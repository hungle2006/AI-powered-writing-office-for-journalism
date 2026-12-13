# Native Search V2 — bounded retrieval and expanded corpus candidate

This increment reuses the pinned HTTPS fetcher, SQLite FTS5, durable source
snapshots, existing D1 import contract and read-only Worker. No commercial
search API, API key, AI token, browser service, or new public endpoint.

## Operator retrieval (local or isolated runner)
Create a JSON array with one to four public targets, for example:
```json
[
  {"method":"discover","url":"https://example.org/sitemap.xml"},
  {"method":"read","url":"https://example.org/"},
  {"method":"registry","query":"wind energy","limit":5}
]
```
Run from repository root:
```sh
python -m services.search_engine --db search.sqlite retrieval-prepare targets.json > preview.json
python -m services.search_engine --db search.sqlite retrieval-run preview.json --approve EXACT_SHA256_FROM_PREVIEW
```
Use UTF-8 files (PowerShell 7 or cmd). The preview is offline; approval
binds exact targets. Index only authorized reusable text by setting method
to index and reuse_confirmed to true. Registry hits are metadata candidates,
never evidence or an automatic publisher fetch. Discovered same-origin links
are not followed by this command; review and approve another plan. The legacy
crawler remains unchanged. This retrieval path does not enqueue robots
sitemap URLs or drain the legacy crawler frontier.
403, CAPTCHA, noindex and robots denial require authorized alternatives;
429 pauses the host for this run. No proxy or automatic retry. Dynamic
pages are diagnosed rather than falsely indexed. The existing PDF/OCR and
OA full-text engines remain the authorized document routes.

## D1 candidate
Schema v4 expands the four-source v3 corpus to eight: GDP per capita, GDP
growth, access to electricity and Internet use in Viet Nam (WDI 2024).
The four new exact URLs were checked via Firecrawl and returned HTTP 200,
with one matching VNM observation each. This is not evidence of runner
or Worker reachability. All WDI indicators remain one publisher.

The Native Search GitHub batch workflow validates and uploads both the v3
baseline and the v4 candidate separately on relevant pull requests or a
manual run. Uploading a candidate does not change or activate any index. Review output
and exact hashes, deploy the additive Worker allowlist, then apply the
validated eight-entry D1 transaction in the dedicated database only.
Do not change SEARCH_CORPUS_VERSION=2. Reapply the old v3 artifact for
rollback; archived source receipts remain readable. No production write
from this PR.

## Remaining gates
- Actual runner collection, D1 isolated transaction and owner-approved
  production searches for both old and new topics.
- Browser rendering with network isolation, explicit egress and no access
  bypass, and richer source discovery across publishers.
- Integration of local retrieval into the existing owner-approved Harness
  runtime, with durable per-round checkpoints and explicit new public queries.
- Broader reviewed, licensed corpus, retention and resource budgets.
- Never equate source retrieval or metadata with independent verification.
