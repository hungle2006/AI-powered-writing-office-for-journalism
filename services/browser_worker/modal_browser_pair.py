"""Two private Modal browser commissioning functions, not live browse APIs."""

from pathlib import Path

import modal

from browser_fixture import render_inline_fixture
from modal_browser_build import BUILD_STEP_TIMEOUT_S, PLAYWRIGHT_VERSION, _install_chromium

PROJECT_DIR = Path(__file__).resolve().parent
# Bake only the three reviewed modules. Do not mount the repository, home,
# credentials, research data, or a volume into either function.
image = (
    modal.Image.debian_slim(python_version="3.12")
    .env({"PLAYWRIGHT_BROWSERS_PATH": "/ms-playwright", "PYTHONPATH": "/root"})
    .add_local_file(PROJECT_DIR / "modal_browser_build.py", "/root/modal_browser_build.py", copy=True)
    # This bounds the install function, not the registry import, queue,
    # deployment, or total bill. The operator preflight still checks those.
    .run_function(_install_chromium, args=(PLAYWRIGHT_VERSION,), cpu=1.0, memory=1024,
                  timeout=BUILD_STEP_TIMEOUT_S, include_source=False)
    .add_local_file(PROJECT_DIR / "browser_fixture.py", "/root/browser_fixture.py", copy=True)
    .add_local_file(PROJECT_DIR / "modal_browser_pair.py", "/root/modal_browser_pair.py", copy=True)
)

app_01 = modal.App("office-browser-01", include_source=False)
app_02 = modal.App("office-browser-02", include_source=False)

WORKER_LIMITS = {
    "image": image,
    # Request and hard cap must both be explicit. Scalar values only request resources.
    "cpu": (1.0, 1.0),
    "memory": (1024, 1024),
    "gpu": None,
    "min_containers": 0,
    "max_containers": 1,
    "buffer_containers": 0,
    "scaledown_window": 2,
    "retries": 0,
    "timeout": 30,
    "startup_timeout": 30,
    "block_network": True,
    "restrict_modal_access": True,
    "allow_pickle": False,
    "single_use_containers": True,
}


def _probe(node_id):
    # Import lazily: loading the deployment module does not start Chromium.
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        result = render_inline_fixture(playwright.chromium)
    return {
        "schema": "office.modal-browser-receipt.v1",
        "node_id": node_id,
        "scope": "fixed_inline_fixture",
        **result,
    }


# No callable URL, web endpoint decorator, arbitrary input or live browse.
# Getting an SDK client with permission remains the provider's auth boundary.
@app_01.function(name="probe", **WORKER_LIMITS)
def probe_01():
    return _probe("modal-01")


@app_02.function(name="probe", **WORKER_LIMITS)
def probe_02():
    return _probe("modal-02")
