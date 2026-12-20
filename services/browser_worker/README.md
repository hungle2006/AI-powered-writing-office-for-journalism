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
and a real smoke test. An application host allowlist is not an isolation boundary.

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

## Modal CPU commissioning (staged)

`modal_browser_pair.py` defines two independent **private SDK Functions**:
`office-browser-01/probe` and `office-browser-02/probe`, separate from
Jeeves. Both run the same fixed inline research fixture that the isolated
Docker smoke tests, including a clean second context and explicit browser
shutdown. They have no URL or HTML parameter, no Web Function, no volume or
secret mounted, no runtime egress, no platform API access from the container,
and no pickle payload. They request CPU only, one disposable container per
app, no warm instances, no retries, a 30-second startup/execution limit for
each phase and a two-second idle scale-down window.

The ordinary CI workflow imports the pinned Modal SDK **without credentials**.
Its Docker test exercises the shared fixture inside a non-root,
network-isolated container; that dedicated Docker test is distinct from
Modal's remote runtime. Local exact-call test with Chromium installed:

```sh
OFFICE_TEST_CHROMIUM=1 python -m unittest discover -s services/browser_worker -p test_modal_browser_pair.py -v
```

No deployment workflow invokes these functions. Before deploying the first
pair, verify the two credentials' workspace and rotation, same-workspace
budget, runtime eligibility and conservative image build/cold-start cost.
Only after separate verification use one guarded live synthetic probe and
collect provider deployment/cleanup evidence. A fixed-fixture receipt is not
a live web-reading receipt. These apps never handle a user URL, an access
challenge, or a real research task, and the serving planner does not route
tasks to them. Live retrieval needs its own approved network-isolation and
quota path through the existing Harness.
