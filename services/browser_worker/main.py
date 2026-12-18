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
hosts = set(os.environ.get("BROWSER_ALLOWED_HOSTS", "example.com").lower().split(","))
def allowed(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.hostname in hosts and not p.username and not p.password and p.port in (None, 443)

class Request(BaseModel):
    url: str

@app.get("/health")
async def health():
    return {"ready": bool(key), "busy": lock.locked()}

@app.post("/browse")
async def browse(req: Request, authorization: str = Header(default="")):
    if not key or not secrets.compare_digest(authorization, "Bearer " + key):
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
                    try:
                        ok = allowed(r.request.url)
                    except ValueError:
                        ok = False
                    if ok:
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
