"""Sealed image entry point: fixed inline fixture, not a public HTTP service."""
import json
import os
import socket

from browser_fixture import render_inline_fixture


def main():
    if os.getuid() == 0 or {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise SystemExit("Fixed browser fixture requires non-root execution with no external network.")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        receipt = render_inline_fixture(playwright.chromium)
    print(json.dumps(receipt, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
