# Search Server deployment candidate

The existing Python crawler and FTS5 index remain authoritative. This package does not deploy an online instance by itself. No Search API, AI calls, GPU or new paid service is required. Cloudflare Primary inventory on 2026-12-09 had no configured DNS zones or tunnels. A running Linux/Windows Docker host, trusted HTTPS hostname, Access service credential and owner allowlist are prerequisites for remote acceptance.

## Start a durable local instance
From the repository root, generate a random URL-safe token using a trusted local password manager or Python secrets; store it only in the operator's local environment, not Git or chat. Export/set OFFICE_SEARCH_TOKEN, then:
```sh
docker compose -f services/search_engine/compose.yaml up -d --build
docker compose -f services/search_engine/compose.yaml ps
docker compose -f services/search_engine/compose.yaml exec search python -m services.search_engine --db /data/index.sqlite seed https://example.org/
docker compose -f services/search_engine/compose.yaml exec search python -m services.search_engine --db /data/index.sqlite crawl --limit 1 --depth 0
docker compose -f services/search_engine/compose.yaml exec search python -m services.search_engine --db /data/index.sqlite search "example domain"
```
The named volume persists across container restarts. Do not run compose down -v. The service runs unprivileged, read-only root filesystem, limited resources, and the host publishes only localhost. The explicit container bind accepts network traffic inside the container; use a dedicated Docker network, current Docker version and host firewall; never publish the port to 0.0.0.0. Keep one server and one crawler per volume. Seed/crawl/purge are operator CLI commands only.

## Connect Vercel
Use a named Cloudflare Tunnel on the Docker host, with an owned hostname, a service-auth-only Access application and a dedicated Access service token. Point its origin to http://127.0.0.1:8765 and set the origin HTTP Host header to 127.0.0.1:8765. Do not publish an unauthenticated tunnel or configure a bypass policy. Verify TLS and Access rejects requests without its credential. A different reviewed TLS proxy requires an equivalent service authentication policy and client adaptation.

Set server-only Vercel variables (Preview first):
- OFFICE_SEARCH_ENABLED=1
- OFFICE_SEARCH_OWNERS (comma-separated verified Cloud user UUIDs, not emails)
- OFFICE_SEARCH_URL (exact trusted HTTPS origin, no trailing slash, no path)
- OFFICE_SEARCH_TOKEN (same private service token as Docker)
- OFFICE_SEARCH_ACCESS_ID and OFFICE_SEARCH_ACCESS_SECRET (dedicated Access service token).
Do not disclose credentials or send the existing session cookie to the remote service. Disable by setting OFFICE_SEARCH_ENABLED=0. Missing config fails closed.

Call the existing same-origin POST /api/cloud with a valid Google session and Origin. Actions: search_status; search_query (query, limit); search_read (id, offset, length); search_research (query, limit). The last three require expected_owner and consent=true on the exact user-reviewed public query/snapshot reference. No arbitrary URLs, project payloads, crawler writes or AI calls are accepted. Upstream result shapes and research digest are validated. Text is untrusted retrieval, not verified factual evidence. There is a process-local 60 requests/minute bound; this is not distributed rate limiting.

## Backup / source removal
Use the maintenance CLI inside the container: python -m services.search_engine.maintenance --db /data/index.sqlite backup /data/backup.sqlite ; export the backup securely to a separate disk. Verify restore in a separate volume. For a source removal: python -m services.search_engine.maintenance --db /data/index.sqlite purge https://example.org/ . This removes current search rows and snapshots and creates a frontier tombstone. Explicit operator refresh can re-enable a URL. Old backups, SQLite free pages and WAL may retain bytes; rotate backups, establish retention and secure deletion procedures before public deployment. No automated scheduler or public crawl endpoint.

## Acceptance gates
1. Unit and HTTP tests; exact SHA Safety CI.
2. Docker image build and restart: corpus and evidence persist; backup/reopen/restore.
3. Named TLS tunnel with Access deny/allow smoke, owner isolation, error handling, no query/credential logging.
4. Vercel Preview same-origin authenticated real query; test disabled flag and rejected owner.
5. Verify production host, firewall/egress isolation, backups and storage limits; only then enable production. This candidate is not an online acceptance result. No existing D1, OAuth, AI quota or GPU configuration changed.

## Measured container acceptance — 2026-12-09
[Push container CI #48322938276](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48322938276) passed on `e19e272`: one live IANA page indexed, one source returned over authenticated local HTTP before and after restart, database backup opened successfully. [PR container CI #48322982841](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48322982841) and [Safety CI #48322982855](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48322982855) passed as well. No AI calls. The gateway session and transport in that CI are fixtures; remote TLS and Vercel owner acceptance are NOT demonstrated. Subsequent changes require new CI on the reconciled commit.

PR #60 updated the Decision Engine and overlapped the Cloud gateway and Safety CI file. The Search branch reconciles those changes without overwriting Decision Engine routes/tests. Added local TLS transport checks for trusted/untrusted certificates, hostname mismatch and redirect rejection, and a same-origin gateway route test for the owner boundary. Local TLS fixture is not a real Cloudflare Access test.

Cloud offers a read-only Native Search panel to explicitly check readiness, then send only the individually approved public query when connected. It displays indexed source candidates without saving them, crawling, or invoking an Agent. Its successful status is not remote acceptance for the separate orchestrator.
