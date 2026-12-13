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
