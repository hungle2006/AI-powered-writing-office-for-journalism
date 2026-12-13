"""Offline HTML renderer; run only in a network-disabled isolated container."""
import json
import sys
from hashlib import sha256

def main():
    raw=sys.stdin.buffer.read(512001)
    if not raw or len(raw)>512000:raise SystemExit("HTML input outside budget")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(timeout=10000)
        try:
            ctx=browser.new_context(offline=True,service_workers="block",accept_downloads=False)
            ctx.route("**/*",lambda route:route.abort())
            page=ctx.new_page()
            page.set_default_timeout(5000)
            page.set_content(raw.decode("utf-8"),wait_until="domcontentloaded",timeout=5000)
            title=page.title()[:300]
            body=page.locator("body").inner_text(timeout=5000)[:20000]
            try:
                import trafilatura
                extracted=trafilatura.extract(page.content(),include_comments=False,include_tables=True)
                if extracted:body=extracted[:20000]
            except ImportError:pass
            print(json.dumps({"title":title,"excerpt":body[:1200],"input_sha256":sha256(raw).hexdigest(),
                              "storage":"none","verification":"rendered_local_html_not_fact_verified"},ensure_ascii=False))
        finally:browser.close()
if __name__=="__main__":main()
