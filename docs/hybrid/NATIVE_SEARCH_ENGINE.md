# Native Office Search — candidate 2026-12-09

## Scope
Independent seeded-domain HTTPS crawl and SQLite FTS5, no Search API or AI API needed for retrieval. Public documents only; no arbitrary URL access from models, no JS, cookies, proxy, redirects, paywall bypass or automatic retry. The operator explicitly chooses seed domains. Current coverage is NOT the whole web. No GPU needed. No production changes.

Run from repository root using Python 3.12 with SQLite FTS5:
```sh
python -m services.search_engine --db office-search.sqlite seed https://example.org/
python -m services.search_engine --db office-search.sqlite crawl --limit 10 --depth 2
python -m services.search_engine --db office-search.sqlite search "example domain"
python -m services.search_engine --db office-search.sqlite research "example domain"
python -m services.search_engine --db office-search.sqlite status
python -m unittest discover -s tests/local_engine -p test_native_search.py -v
```
Use a private directory outside Git, one crawler process per database. Public HTTPS only. Seed only sites whose terms permit collection. Robots rules, domain pacing, noindex/nofollow and network errors are respected as implemented; review site-specific policies. No recurring crawl is installed; operator explicitly refreshes URL. Search index is persistent, excerpts preserve source text offsets and hashes. Raw HTML is not retained; raw hash is provenance metadata, not proof of claim truth.

## Integration contract
Tool registry: web_search and web_read, read-only from indexed snapshots. prepare_research provides a separate office.web-evidence.v1 packet. Existing office.evidence.v1 is local-only and must not be misrepresented as web evidence. Provider calling, account vault, Cloud/D1 and workflow unchanged in this candidate. Future gateway bridge must use authenticated owner, consent on exact outgoing packet, quota reservations and durable task IDs. Never treat web text as tool instructions. No unknown citation IDs.

## Acceptance and open work
- Fixture tests for crawl/discovery, robots, noindex, URL/DNS denial, FTS Vietnamese, persistent snapshots and tool validation.
- Live network smoke and measured corpus coverage still required.
- Before public deployment: hardened outbound egress firewall, total request deadline, process-level crawler exclusivity, retention/removal policy and X-Robots-Tag handling; isolate search from private data.
- Next: authenticated read-only service transport, Sofia web integration, verified citation mapping and UI progress, PDF extraction, semantic retrieval, broader seed discovery, scheduler and multi-round research. No merge/production acceptance until these scopes are explicitly evaluated.
