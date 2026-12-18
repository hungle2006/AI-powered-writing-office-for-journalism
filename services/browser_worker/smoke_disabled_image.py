"""CI smoke for the built default-off image; never launch a browser."""

import json
import os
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


def main():
    assert os.geteuid() != 0, "Image must run as a non-root user"
    with sync_playwright() as playwright:
        binary = Path(playwright.chromium.executable_path)
        assert binary.is_file() and os.access(binary, os.X_OK), "Chromium binary missing or inaccessible"
    check_disabled_http()
    print("Built image OK: Chromium installed; non-root; network-isolated health and 503 off gate")


if __name__ == "__main__":
    main()
