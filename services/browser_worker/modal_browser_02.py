"""Private accessibility smoke worker: fixed synthetic content, CPU only."""
import modal

APP_NAME = "office-browser-worker-02"
SCHEMA = "office.browser.accessibility-smoke.v1"
app = modal.App(APP_NAME)
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("playwright==1.52.0")
         .run_commands("python -m playwright install --with-deps chromium"))

FIXTURE = """<!doctype html><html lang="vi"><meta charset="utf-8">
<main><h1>Biểu mẫu kiểm thử</h1><form>
<label for="topic">Chủ đề</label><input id="topic" name="topic">
<button type="button" id="preview">Xem trước</button>
</form><a id="help" href="#info">Hướng dẫn</a><p id="info">Dữ liệu giả lập.</p></main></html>"""


@app.function(image=image, cpu=0.5, memory=1024, gpu=None, min_containers=0, max_containers=1,
              scaledown_window=15, timeout=40, startup_timeout=120, retries=0,
              block_network=True, restrict_modal_access=True, allow_pickle=False,
              single_use_containers=True)
def accessibility_smoke():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--disable-background-networking",
            "--disable-sync", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"])
        try:
            context = browser.new_context(viewport={"width": 390, "height": 720},
                                          java_script_enabled=False,
                                          service_workers="block", accept_downloads=False)
            try:
                context.route("**/*", lambda route: route.abort())
                page = context.new_page()
                page.set_content(FIXTURE, wait_until="domcontentloaded", timeout=5000)
                checks = {
                    "lang_vi": page.locator("html").get_attribute("lang") == "vi",
                    "heading_named": page.get_by_role("heading", name="Biểu mẫu kiểm thử", exact=True).is_visible(),
                    "input_labelled": page.get_by_role("textbox", name="Chủ đề", exact=True).is_visible(),
                    "button_named": page.get_by_role("button", name="Xem trước", exact=True).is_visible(),
                    "link_named": page.get_by_role("link", name="Hướng dẫn", exact=True).is_visible(),
                }
                order = []
                for expected_id in ("topic", "preview", "help"):
                    page.keyboard.press("Tab")
                    if page.locator("#" + expected_id).evaluate("(node) => node === document.activeElement"):
                        order.append(expected_id)
                checks["keyboard_order"] = order == ["topic", "preview", "help"]
            finally:
                context.close()
        finally:
            browser.close()
    return {"schema": SCHEMA, "checks": checks, "network_used": False, "ai_calls": 0}


def verify_receipt(result):
    expected = {"lang_vi": True, "heading_named": True, "input_labelled": True,
                "button_named": True, "link_named": True, "keyboard_order": True}
    return (isinstance(result, dict) and set(result) == {"schema", "checks", "network_used", "ai_calls"}
            and result["schema"] == SCHEMA and isinstance(result["checks"], dict)
            and set(result["checks"]) == set(expected)
            and all(result["checks"][name] is True for name in expected)
            and result["network_used"] is False and type(result["ai_calls"]) is int
            and result["ai_calls"] == 0)
