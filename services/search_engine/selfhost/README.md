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

The manual workflow now supplies a SearXNG release index digest from the official Docker Hub registry (2026.12.6 release) and the official Playwright Python v1.56.1-noble version tag, resolved to an immutable digest before the Docker build. A push changing the workflow on main triggers one deployment acceptance run. No cron or live API integration is added. The repository is public: never submit personal research queries or credentials to Actions logs or inputs. These fixtures test the software only; real user research requires an authorized runtime. No public listener or persistent service is started.
