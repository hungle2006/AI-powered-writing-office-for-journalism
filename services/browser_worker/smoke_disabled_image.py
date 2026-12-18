"""Verify the default-off image and render fixed inline HTML in sealed CI."""

import json
import os
import socket
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from playwright.sync_api import sync_playwright


def check_disabled_http():
    # The CI job uses a sealed container with only loopback networking.
    opener = build_opener(ProxyHandler({}))
    origin = "http://127.0.0.1:8080"
    for _ in range(30):
        try:
            with opener.open(origin + "/health", timeout=1) as response:
                assert json.load(response) == {"ready": False, "busy": False}
            break
        except (URLError, TimeoutError):
            time.sleep(0.2)
    else:
        raise AssertionError("The worker did not report disabled health")

    request = Request(origin + "/browse", data=b'{"url":"https://example.invalid/"}',
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener.open(request, timeout=2):
            raise AssertionError("Disabled browser endpoint unexpectedly accepted a request")
    except HTTPError as error:
        with error:
            assert error.code == 503
            assert json.load(error)["detail"] == "Browser pilot disabled or not configured"


def check_inline_chromium(chromium):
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
                assert page.title() == "Isolated research fixture"
                assert page.evaluate("localStorage.getItem('fixture')") is None
                if not previous_context_closed:
                    page.evaluate("localStorage.setItem('fixture', 'first')")
                    assert page.evaluate("localStorage.getItem('fixture')") == "first"
            finally:
                context.close()
    finally:
        browser.close()
    assert not browser.is_connected(), "Chromium did not disconnect on close"


def main():
    assert os.geteuid() != 0, "Image must run as a non-root user"
    assert {name for _, name in socket.if_nameindex()} == {"lo"}, "Expected only loopback"
    check_disabled_http()
    with sync_playwright() as playwright:
        binary = Path(playwright.chromium.executable_path)
        assert binary.is_file() and os.access(binary, os.X_OK), "Chromium binary missing or inaccessible"
        check_inline_chromium(playwright.chromium)
    check_disabled_http()
    print("Built image OK: non-root; loopback only; inline JS rendered and Chromium closed; HTTP stays disabled")


if __name__ == "__main__":
    main()
