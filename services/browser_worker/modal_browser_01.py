"""Private Modal CPU browser pilot. No web endpoint, arbitrary input, or network."""
import modal

APP_NAME = "office-browser-worker-01"
SCHEMA = "office.browser.layout-smoke.v1"
app = modal.App(APP_NAME)
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("playwright==1.52.0")
         .run_commands("python -m playwright install --with-deps chromium"))

# A fixed synthetic responsive document; this is not user content or an arbitrary HTML renderer.
FIXTURE = """<!doctype html><meta charset=utf-8><style>
*{box-sizing:border-box}body{margin:0;padding:16px;background:#0d1526;color:#e2e8f0;font:16px sans-serif}
main{max-width:700px;margin:auto;background:#121d32;padding:16px;border:1px solid #172438}
h1{font-size:22px;margin:0 0 12px}p{overflow-wrap:anywhere}
button{padding:8px 12px;border:1px solid #e58fb8;background:#172438;color:#e2e8f0}
</style><main><h1>Office browser layout fixture</h1><p>Generated public test text only.</p><button>Read more</button></main>"""


@app.function(image=image, cpu=0.5, memory=1024, gpu=None, min_containers=0, max_containers=1,
              scaledown_window=15, timeout=40, startup_timeout=120, retries=0,
              block_network=True, restrict_modal_access=True, allow_pickle=False,
              single_use_containers=True)
def layout_smoke():
    from playwright.sync_api import sync_playwright
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--disable-background-networking",
            "--disable-sync", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"])
        try:
            for width in (390, 1280):
                context = browser.new_context(viewport={"width": width, "height": 720}, java_script_enabled=False,
                                              service_workers="block", accept_downloads=False)
                try:
                    context.route("**/*", lambda route: route.abort())
                    page = context.new_page()
                    page.set_content(FIXTURE, wait_until="domcontentloaded", timeout=5000)
                    ratio = page.evaluate("() => ({scrollWidth:document.documentElement.scrollWidth, innerWidth:innerWidth})")
                    rows.append({"width": width, "horizontal_overflow": ratio["scrollWidth"] > ratio["innerWidth"],
                                 "heading_visible": page.locator("h1").is_visible(),
                                 "button_visible": page.get_by_role("button", name="Read more").is_visible()})
                finally:
                    context.close()
        finally:
            browser.close()
    return {"schema": SCHEMA, "rows": rows, "network_used": False, "ai_calls": 0}


def verify_receipt(result):
    return result == {"schema": SCHEMA, "rows": [
        {"width": width, "horizontal_overflow": False, "heading_visible": True, "button_visible": True}
        for width in (390, 1280)], "network_used": False, "ai_calls": 0}
