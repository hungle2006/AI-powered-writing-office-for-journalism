"""Owner-only commissioning of the independently scoped accessibility fixture."""
import argparse
import hashlib
import os
import subprocess
from datetime import datetime, timezone
from modal_identity import TOKEN_ID, TOKEN_SECRET, _lookup

START = datetime(2026, 12, 22, 10, 24, tzinfo=timezone.utc)
STOP = datetime(2026, 12, 22, 16, 0, tzinfo=timezone.utc)
WORKSPACE_SLUG = "leminhhungleminhhung01012006"
ENVIRONMENT_NAME = "office-browser-02"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("identity", "commission"), required=True)
    parser.add_argument("--expected-workspace-sha256", default="")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if not START <= now < STOP:
        raise SystemExit("HELD: commissioning window expired.")
    key = os.environ.get("MODAL_TOKEN_ID", "")
    secret = os.environ.get("MODAL_TOKEN_SECRET", "")
    if not TOKEN_ID.fullmatch(key) or not TOKEN_SECRET.fullmatch(secret):
        raise SystemExit("HELD: missing or invalid commissioning credential.")
    identity, reason = _lookup(key, secret, START, now, expected_slug=WORKSPACE_SLUG, run=subprocess.run)
    if identity is None:
        raise SystemExit("HELD: independent workspace identity not verified: " + reason)
    digest = hashlib.sha256(identity.encode()).hexdigest()
    if args.mode == "identity":
        print("PASS: secondary workspace identity hash " + digest)
        return
    if args.expected_workspace_sha256 != digest:
        raise SystemExit("HELD: expected workspace hash mismatch.")
    import modal
    from modal_browser_02 import app, APP_NAME, verify_receipt
    app.deploy(environment_name=ENVIRONMENT_NAME, name=APP_NAME)
    result = modal.Function.from_name(APP_NAME, "accessibility_smoke", environment_name=ENVIRONMENT_NAME).remote()
    if not verify_receipt(result):
        raise SystemExit("HELD: invalid accessibility receipt.")
    print("PASS: Modal worker 02 accessible names and keyboard focus order, offline, no AI.")


if __name__ == "__main__":
    main()
