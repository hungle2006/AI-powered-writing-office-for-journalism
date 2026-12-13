# Optional self-hosted tools (no document corpus)

SearXNG: configure a reviewed image digest and random secret in the shell,
then `docker compose up` in this directory. It binds only loopback, not the
Internet. JSON search is enabled. Verify engine names against the selected
image; configure only sources with permitted access. For Production use an
operator-controlled authenticated HTTPS gateway on an already verified free
host; never expose this loopback service directly or use a random instance.
The repository does not provision a server or incur hosting charges.

Browser/extraction: run the offline renderer in an isolated Docker container
with --network none, no mounted personal directories, no credentials and a
bounded stdin containing HTML you are authorized to read. It uses Playwright
and optionally Trafilatura; the browser can run inline scripts but cannot
load any external resources. This is not full live browser navigation or a
Crawl4AI remote service. No CAPTCHA/paywall bypass. Use existing Cloud web
reader first. For full JS egress a separately reviewed isolated browser
gateway with robots and network policy is still required.

## GitHub Actions acceptance (not a hosted production backend)

Use the manual workflow `Zero Corpus self-host acceptance` with reviewed pinned official image digests. Each optional job starts a disposable instance solely to test this repository: a single fixed public SearXNG query or an offline synthetic HTML browser fixture. It uses a standard runner, read-only repository permissions, short job timeouts, no user credentials, no public tunnel, no persistence and no research artifact. The SearXNG test uses loopback and tears down the container. The browser test runs with Docker networking disabled. Image digests must match the tested dependency version; CI cannot guarantee upstream engines are available. No job is automatically scheduled or called by the production API. Verify available included Actions usage and spending controls before dispatching. GitHub-hosted Actions are for repository development/testing/deployment, not a general serverless production service: https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features . For live browser service use a separately verified permitted runtime, or the existing local self-host path. No paid service is enabled.

## Default acceptance images

The acceptance workflow uses the official SearXNG 2026.12.6 release image
digest and an immutable MCR index digest for the official Playwright Python
1.66.0 Noble image. The Dockerfile installs the matching Python package.
The offline browser fixture and one fixed public arXiv query via loopback
SearXNG are checked on affected pull requests, matched main pushes, and
manual CI dispatch. JSON API health alone is not acceptance: the test needs
a validated arXiv result and logs only counts and a failure flag. The
default allowlist is arXiv only. If adding Wikipedia later, review the
engine's operator-contact requirement and result display type; no contact
is fabricated or put in the public template.
https://docs.searxng.org/_modules/searx/engines/wikipedia.html
No cron or production dispatch is added. The source repository is public:
never send personal research queries or credentials to these workflows.
The offline test proves synthetic HTML script execution only, not browser
navigation or live upstream access.
