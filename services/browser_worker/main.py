import os, asyncio, secrets, base64
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from playwright.async_api import async_playwright
import uvicorn

app = FastAPI()
lock = asyncio.Lock()
key = os.environ.get("BROWSER_API_KEY", "")
# Explicit host allowlist; production also requires network-level egress isolation.
hosts = {host.strip().lower() for host in os.environ.get("BROWSER_ALLOWED_HOSTS", "").split(",") if host.strip()}
pilot_configured = (
    os.environ.get("BROWSER_PILOT_ENABLED") == "1"
    and len(key) >= 32 and key.isascii() and key.isprintable() and not any(c.isspace() for c in key)
    and bool(hosts)
)
expected_authorization = f"Bearer {key}".encode()


def allowed(url):
    try:
        p = urlsplit(url)
        return (
            p.scheme == "https" and p.hostname in hosts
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
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                context = await browser.new_context(service_workers="block", accept_downloads=False)
                async def route(r):
                    if allowed(r.request.url):
                        await r.continue_()
                    else:
                        await r.abort()
                await context.route("**/*", route)
                page = await context.new_page()
                await page.goto(req.url, wait_until="domcontentloaded", timeout=60000)
                return {"url": page.url, "title": await page.title(), "text": (await page.locator("body").inner_text(timeout=15000))[:100000], "screenshot": base64.b64encode(await page.screenshot(timeout=15000)).decode()}
            finally:
                await browser.close()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
