"""Verify two separately provisioned tokens, without deploy or invocation."""

import argparse
from datetime import datetime, timezone
import os
import re
import subprocess
import sys
import tempfile

MAX_OUTPUT = 16_384
TOKEN_ID = re.compile(r"ak-[A-Za-z0-9_-]{8,128}")
TOKEN_SECRET = re.compile(r"as-[A-Za-z0-9_-]{8,128}")
WORKSPACE_LINE = re.compile(r"hungle2006 \(([A-Za-z0-9_-]{4,128})\)")
CREATED_LINE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC")


def _single(output, label):
    rows = [line[len(label):].strip() for line in output.splitlines() if line.startswith(label)]
    return rows[0] if len(rows) == 1 else ""


def _identity(output, token_id, not_before, now):
    if len(output) > MAX_OUTPUT:
        return None
    match = WORKSPACE_LINE.fullmatch(_single(output, "Workspace:"))
    created = _single(output, "Created at:")
    if not match or _single(output, "Token:") != token_id or not CREATED_LINE.fullmatch(created):
        return None
    try:
        instant = datetime.strptime(created, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return match[1] if not_before <= instant <= now else None


def verify_pair(source, not_before, now, *, run=subprocess.run):
    """Return only success/failure; CLI output and all credential fields stay private."""
    if any(stamp.tzinfo is None for stamp in (not_before, now)) or not_before > now:
        return False
    pairs = [(source.get(f"MODAL_TOKEN_ID_{i:02d}", ""), source.get(f"MODAL_TOKEN_SECRET_{i:02d}", ""))
             for i in (1, 2)]
    if not all(TOKEN_ID.fullmatch(key) and TOKEN_SECRET.fullmatch(secret) for key, secret in pairs):
        return False
    if pairs[0][0] == pairs[1][0] or pairs[0][1] == pairs[1][1]:
        return False
    identities = []
    try:
        for key, secret in pairs:
            with tempfile.TemporaryDirectory(prefix="modal-identity-") as isolated:
                env = {
                    "HOME": isolated, "MODAL_CONFIG_PATH": os.path.join(isolated, "absent.toml"),
                    "PATH": os.defpath, "TZ": "UTC", "LC_ALL": "C.UTF-8",
                    "TERM": "dumb", "COLUMNS": "200", "NO_COLOR": "1",
                    "MODAL_TOKEN_ID": key, "MODAL_TOKEN_SECRET": secret,
                }
                result = run([sys.executable, "-I", "-m", "modal", "token", "info"],
                             env=env, cwd=isolated, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
            identity = (None if result.returncode else
                        _identity(result.stdout.decode("utf-8"), key, not_before, now))
            if identity is None:
                return False
            identities.append(identity)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return False
    return identities[0] == identities[1]


def main():
    parser = argparse.ArgumentParser(description="Read-only Modal pair identity check")
    parser.add_argument("--not-before", required=True, metavar="UTC_ISO_TIMESTAMP")
    options = parser.parse_args()
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", options.not_before):
            raise ValueError
        cutoff = datetime.fromisoformat(options.not_before)
    except ValueError:
        print("HELD: invalid UTC credential creation cutoff.")
        return 2
    ok = verify_pair(os.environ, cutoff, datetime.now(timezone.utc))
    print("PASS: two distinct recent credentials for the pinned Modal workspace."
          if ok else "HELD: Modal credential pair not verified.")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
