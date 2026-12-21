# Northflank browser pilot

Disabled by default. Keep this service out of Production and do not expose it
publicly. The Vercel release does not deploy or enable this container.

Only in an isolated test environment, set `BROWSER_PILOT_ENABLED=1`, a randomly
generated `BROWSER_API_KEY` of at least 32 printable ASCII characters without
whitespace, and an explicit comma-separated `BROWSER_ALLOWED_HOSTS`.
`GET /health` reports configuration only, not whether Chromium, isolation or
egress passed verification. Disabled or incomplete configuration makes
`POST /browse` unavailable (503) without starting Chromium.

One browser at a time, closed after each request. Container scaling and Harness
integration are not implemented. Before considering any live integration, verify
free CPU/RAM, billing, enforced network-level egress isolation, browser sandbox
and a real smoke test. An application host allowlist is not an isolation boundary. Live requests now reject IP-literal/loopback hosts, require exclusively public DNS answers and pin the chosen public IPv4 address in Chromium for the whole browsing session. **These are defense-in-depth only:** host DNS rules cannot replace enforced network-level egress isolation. Keep the pilot disabled without a tested network policy that blocks private, loopback, link-local, metadata and reserved IP ranges at the network boundary.

Run offline HTTP gate checks: `python -m unittest discover -s services/browser_worker`
with the service requirements and `httpx` installed.

The **Browser worker pilot safeguards** workflow also builds this image in CI
and tests it without publishing a port or permitting egress. It checks the
non-root runtime and loopback-only network namespace. It opens Chromium from
the installed image, renders a fixed inline JavaScript fixture, checks that a
fresh context does not inherit page state, and closes Chromium. Health stays
disabled and the browse endpoint returns HTTP 503 both before and after. This
does not send an external request or validate a hosting provider, public
exposure, sandboxing for live browsing, or billing.
