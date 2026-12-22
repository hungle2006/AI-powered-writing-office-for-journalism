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


## Modal private CPU browser worker 01

Deploy only to the restricted Modal environment `office-browser-01` in the
primary workspace, with one concurrent container and zero concurrent GPUs.
Use the dedicated non-expiring service user `office-browser-01-ci` with no
workspace roles, contributor access only to this isolated environment,
and no access to Modal `main`. Store its credential only in GitHub environment
`modal-browser-commissioning`, restricted to repository branch `main`.
Never expose the token to browser clients or store it in source.

The owner-only commissioning workflow still requires a fresh explicit workspace
identity hash and time window; it is not a scheduled workload. Network is blocked,
the CPU function is private and scale-to-zero, and it renders only a fixed
synthetic layout fixture. Deployment persists independently of credential rotation.
It does not activate the Northflank live-browsing gate.

## Northflank Free receipt coordinator (separate image)

Use `Dockerfile.coordinator` for the existing 256 MB Northflank service instead
of the Chromium image. Modal Worker 01 retains browser execution; Cloudflare
retains its existing queue and checkpoints. Northflank validates the fixed
synthetic layout receipt, without launching browsers, calling AI or Modal,
accepting arbitrary documents, or storing job data.

- `GET /healthz` checks the lightweight process. `GET /health` preserves
  `ready:false` for live browsing and reports a separate `coordinator_ready`.
- `POST /browse` stays disabled (503), regardless of environment.
- `POST /validate-layout-receipt` accepts the exact fixed `office.browser.layout-smoke.v1`
  receipt under dedicated bearer authentication (`OFFICE_LAYOUT_RECEIPT_KEY`, at
  least 32 printable ASCII non-whitespace characters). Keep the key server-only;
  absent key disables receipt validation. It rejects unknown fields, unexpected
  results, and oversized bodies. Contract validation is not provenance or
  proof of actual rendering. An authorized caller separately obtains a real
  receipt from the private Modal function; no automated invocation is added.

Build only the coordinator Dockerfile for Northflank, keep existing port 8080,
use the current Free instance, and do not configure recurring calls. The
original Dockerfile remains for isolated legacy/browser safeguards in CI.
Rollback by returning to the previous build configuration with browsing disabled.

## Modal private CPU accessibility worker 02

Worker 02 is a separate offline accessibility and keyboard-navigation fixture,
not a second layout worker and not a quota/failover mechanism. Deploy only to
the existing secondary workspace `leminhhungleminhhung01012006`, restricted
environment `office-browser-02` (one container, zero GPUs). Require verified
Starter budget with zero paid spend and no persistent volumes. Use a dedicated
service user with access only to this environment, not to primary or secondary
`main`. Its credentials belong only in owner-controlled GitHub environment
`modal-browser-02-commissioning` restricted to main, with distinct secret names.
The fixed owner-only workflow verifies workspace identity and a short explicit
commissioning window before deploying and calling the synthetic fixture once.
No provider fallback, real document, live website, API endpoint, or job dispatch.
