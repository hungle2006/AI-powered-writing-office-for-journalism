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
Tool registry: web_search and web_read, read-only from indexed snapshots. prepare_research provides a separate office.web-evidence.v1 packet. Existing office.evidence.v1 is local-only and must not be misrepresented as web evidence. The local agent_bridge uses the existing AccountGateway and Queue, binds exact outgoing packet consent, reserves a durable one-time dispatch and checks citation IDs. It has no web route and requires an authenticated embedding app. Provider gateway, account vault, Cloud/D1 and web workflow remain unchanged. Never treat web text as tool instructions. No unknown citation IDs.

## Acceptance and open work
- Fixture tests for crawl/discovery, robots, noindex, URL/DNS denial, FTS Vietnamese, persistent snapshots and tool validation.
- Live network smoke and measured corpus coverage still required.
- Before public deployment: hardened outbound egress firewall, total request deadline, process-level crawler exclusivity, retention/removal policy; isolate search from private data.
- Next: remote authenticated service transport, Sofia web integration (local bridge exists), verified citation mapping and UI progress, PDF extraction, semantic retrieval, broader seed discovery, scheduler and multi-round research. No merge/production acceptance until these scopes are explicitly evaluated.

Run bridge fixture tests: `python -m unittest discover -s tests/local_engine -p 'test_native_search*.py' -v`. The bridge uses mock inference in tests, not live AI. Complex wildcard robots directives conservatively block a host pending a compliant parser. X-Robots-Tag noindex/nofollow is handled conservatively for all agents.

## Local service
Set OFFICE_SEARCH_TOKEN locally to a strong random 32–128 character URL-safe secret (never commit it). Run `python -m services.search_engine.api --db office-search.sqlite`. The listener is 127.0.0.1:8765 only. Use Authorization: Bearer <token> with GET /v1/tools, GET /v1/status, POST /v1/tools/execute (JSON name and args), or POST /v1/research (JSON query and optional limit). The connection opens the index in SQLite read-only mode; no crawler command or arbitrary fetch is exposed. This is not a remote Vercel integration; do not expose the port publicly. A private TLS gateway and owner authorization must be reviewed before remote deployment.

## P0 hardening and live acceptance gate
- The crawler now serializes runs for each local SQLite index via a sidecar
  SQLite lock. Use a single local disk and a consistent database path. Do not
  remove the sidecar while a crawler is active. An interrupted process releases
  the lock; pending URLs remain durable, and failed URLs require explicit
  refresh instead of an automatic replay.
- Each HTTPS fetch now has a 20-second overall deadline including DNS and TLS,
  along with existing I/O and byte limits. Crawl output groups failures by a
  reason code, without retaining response text in diagnostics.
- Run `python scripts/smoke_native_search.py` or the **Native Search live smoke**
  workflow. It checks one IANA example-domain page under normal robots handling,
  reopens the private FTS index, and checks a verbatim excerpt and provenance.
  A pass is one-page HTTPS/index retrieval only, not deep research, corpus
  quality, independent claim verification, or a production deployment.
- The managed coding environment returned DNS failure for both IANA example
  domains in a bounded baseline probe. Do not infer the sites were unavailable
  or substitute fixture tests for a live result. The hosted CI result is separate.
- Public/remote Search remains disabled. Egress isolation, source removal and
  retention, broader live coverage, and integration acceptance are still open.

[First measured live result](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48320172012):
1/1 IANA page indexed, 1 source retrieved after reopening SQLite; crawl
1208.42 ms and local search 0.78 ms on that single CI run, with zero AI calls.
The one-page corpus is not a ranking or multi-domain benchmark.

### Text encodings
HTML and plain text can use a bounded HTTP charset allowlist; HTML also
recognizes a declaration in the first 1024 bytes. A UTF-8 BOM takes precedence.
XML is decoded strictly and DTDs remain forbidden. UTF-8, Latin-1, Windows-1252
and Windows-1258 are covered by fixtures, including accented retrieval and a
verbatim excerpt kept in the original script. This is not live multilingual
acceptance, PDF support or a full browser encoding implementation.
