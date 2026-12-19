"""Bounded, self-contained Chromium installer for a Modal image step."""

PLAYWRIGHT_VERSION = "1.52.0"
BUILD_STEP_TIMEOUT_S = 240


def _install_chromium(version):
    """One bounded build step. Modal's builder timeout limits child processes."""
    import subprocess
    import sys

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
         "--only-binary=:all:", f"playwright=={version}"],
        check=True, stdin=subprocess.DEVNULL, timeout=75,
    )
    subprocess.run(
        [sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"],
        check=True, stdin=subprocess.DEVNULL, timeout=155,
    )
