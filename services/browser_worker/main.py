import os, asyncio, secrets, base64, socket, ipaddress, re
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
import uvicorn

app = FastAPI()
lock = asyncio.Lock()
key = os.environ.get("BROWSER_API_KEY", "")
# Explicit host allowlist; production also requires network-level egress isolation.
hosts = {host.strip().lower().rstrip(".") for host in os.environ.get("BROWSER_ALLOWED_HOSTS", "").split(",") if host.strip()}
# Hostnames only: no numeric IPs, wildcards, ports, or loopback aliases.
def valid_host(host):
    if not re.fullmatch(r"(?=.{1,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or ".." in host:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        return True

def public_ipv4(host):
    # DNS validation alone is vulnerable to rebinding; the validated public IP
    # is pinned into Chromium's resolver for this request.
    try:
        addresses = {ipaddress.ip_address(row[4][0]) for row in
                     socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except (OSError, ValueError):
        return None
    if not addresses or len(addresses) > 32 or any(not addr.is_global for addr in addresses):
        return None
    ipv4 = sorted((str(addr) for addr in addresses if addr.version == 4))
    return ipv4[0] if ipv4 else None

def pinned_hosts():
    if not hosts or len(hosts) > 16 or not all(valid_host(h) for h in hosts):
        return None
    resolved = {h: public_ipv4(h) for h in sorted(hosts)}
    return resolved if all(resolved.values()) else None

def resolver_rules(pins):
    entries = [f"MAP {name} {address}" for name, address in sorted(pins.items())]
    entries.append("MAP * ~NOTFOUND")
    return ",".join(entries)
pilot_configured = (
    os.environ.get("BROWSER_PILOT_ENABLED") == "1"
    and len(key) >= 32 and key.isascii() and key.isprintable() and not any(c.isspace() for c in key)
    and bool(hosts) and len(hosts) <= 16 and all(valid_host(h) for h in hosts)
)
expected_authorization = f"Bearer {key}".encode()


def allowed(url):
    try:
        p = urlsplit(url)
        return (
            p.scheme == "https" and p.hostname in hosts and valid_host(p.hostname)
            and p.username is None and p.password is None and p.port in (None, 443)
        )
    except ValueError:
        return False

class Request(BaseModel):
    url: str

@app.get("/health")
async def health():
    # This means configuration is present, not that Chromium or its network was verified.
    return {"ready": pilot_configured, "busy": lock.locked()}

@app.post("/browse")
async def browse(req: Request, authorization: str = Header(default="")):
    if not pilot_configured:
        raise HTTPException(503, "Browser pilot disabled or not configured")
    if not secrets.compare_digest(authorization.encode(), expected_authorization):
        raise HTTPException(401)
    if not allowed(req.url):
        raise HTTPException(403, "Host not allowed")
    if lock.locked():
        raise HTTPException(429, "Worker busy")
    async with lock:
        pins = await asyncio.to_thread(pinned_hosts)
        if not pins:
            raise HTTPException(403, "Host DNS is not public or IPv4 resolution unavailable")
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--host-resolver-rules=" + resolver_rules(pins),
                      "--disable-features=DnsOverHttps,AsyncDns",
                      "--dns-prefetch-disable",
                      "--disable-background-networking",
                      "--disable-sync",
                      "--no-first-run",
                      "--disable-extensions",
                      "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
            )
            try:
                context = await browser.new_context(service_workers="block", accept_downloads=False)
                async def route(r):
                    if allowed(r.request.url) and urlsplit(r.request.url).hostname in pins:
                        await r.continue_()
                    else:
                        await r.abort()
                await context.route("**/*", route)
                page = await context.new_page()
                try:
                    await page.goto(req.url, wait_until="domcontentloaded", timeout=60000)
                    return {"url": page.url, "title": await page.title(), "text": (await page.locator("body").inner_text(timeout=15000))[:100000], "screenshot": base64.b64encode(await page.screenshot(timeout=15000)).decode()}
                except PlaywrightTimeoutError:
                    raise HTTPException(504, "Page load timed out") from None
                except HTTPException:
                    raise
                except Exception:
                    raise HTTPException(502, "Navigation failed") from None
            finally:
                await browser.close()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
