"""Shared fixed Chromium acceptance fixture; never accepts user input or URLs."""


def render_inline_fixture(chromium):
    # CI checks the network namespace first. No input, credentials or website
    # is sent to the browser. This is not a live egress or sandbox attestation.
    origin = "https://fixture.invalid/"
    html = """<!doctype html><title>Isolated research fixture</title>
        <article id="result" aria-live="polite"></article>
        <script>
          setTimeout(() => {
            document.querySelector("#result").textContent = "Rendered by Chromium";
          }, 25);
        </script>"""

    def serve_fixture(route):
        if route.request.url == origin and route.request.is_navigation_request():
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            route.abort()

    browser = chromium.launch(headless=True, timeout=15000)
    try:
        for previous_context_closed in (False, True):
            context = browser.new_context(service_workers="block", accept_downloads=False)
            try:
                context.route("**/*", serve_fixture)
                page = context.new_page()
                page.goto(origin, wait_until="domcontentloaded", timeout=5000)
                page.get_by_text("Rendered by Chromium", exact=True).wait_for(timeout=5000)
                if page.title() != "Isolated research fixture" or page.evaluate("localStorage.getItem('fixture')") is not None:
                    raise RuntimeError("Fixture title or fresh browser context check failed")
                if not previous_context_closed:
                    page.evaluate("localStorage.setItem('fixture', 'first')")
                    if page.evaluate("localStorage.getItem('fixture')") != "first":
                        raise RuntimeError("Fixture could not set isolated browser context state")
            finally:
                context.close()
    finally:
        browser.close()
    if browser.is_connected():
        raise RuntimeError("Chromium did not disconnect on close")
    return {"rendered": True, "fresh_context": True, "browser_closed": True}


