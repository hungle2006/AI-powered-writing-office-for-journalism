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
WORKSPACE_LINE = re.compile(r"([A-Za-z0-9_-]{1,128}) \(([A-Za-z0-9_-]{4,128})\)")
CREATED_LINE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC")


def _single(output, label):
    rows = [line[len(label):].strip() for line in output.splitlines() if line.startswith(label)]
    return rows[0] if len(rows) == 1 else ""


def _identity(output, token_id, not_before, now, *, expected_slug="hungle2006", expected_id=None):
    if len(output) > MAX_OUTPUT:
        return None, "unexpected_reply"
    match = WORKSPACE_LINE.fullmatch(_single(output, "Workspace:"))
    returned_id = _single(output, "Token:")
    if not match or not TOKEN_ID.fullmatch(returned_id):
        return None, "unexpected_reply"
    if match[1] != expected_slug or (expected_id is not None and match[2] != expected_id):
        return None, "workspace_not_expected"
    if returned_id != token_id:
        return None, "token_identity_mismatch"
    created = _single(output, "Created at:")
    if not CREATED_LINE.fullmatch(created):
        return None, "creation_unavailable"
    try:
        instant = datetime.strptime(created, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)
    except ValueError:
        return None, "creation_unavailable"
    return (match[2], "verified") if not_before <= instant <= now else (None, "creation_outside_window")


def check_pair(source, not_before, now, *, run=subprocess.run):
    """Return a bounded diagnostic code; never include CLI output or credentials."""
    if any(stamp.tzinfo is None for stamp in (not_before, now)) or not_before > now:
        return "invalid_time_window"
    pairs = [(source.get(f"MODAL_TOKEN_ID_{i:02d}", ""), source.get(f"MODAL_TOKEN_SECRET_{i:02d}", ""))
             for i in (1, 2)]
    for slot, (key, secret) in enumerate(pairs, 1):
        if not key or not secret:
            return f"missing_credentials_{slot:02d}"
        if not TOKEN_ID.fullmatch(key) or not TOKEN_SECRET.fullmatch(secret):
            return f"credential_format_{slot:02d}"
    if pairs[0][0] == pairs[1][0]:
        return "duplicate_token_id"
    if pairs[0][1] == pairs[1][1]:
        return "duplicate_token_secret"
    identities = []
    for slot, (key, secret) in enumerate(pairs, 1):
        identity, reason = _lookup(key, secret, not_before, now, run=run)
        if identity is None:
            return f"{reason}_{slot:02d}"
        identities.append(identity)
    return "verified" if identities[0] == identities[1] else "workspace_ids_differ"


def _lookup(key, secret, not_before, now, *, expected_slug="hungle2006", expected_id=None, run):
    try:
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
        if result.returncode:
            return None, "cli_unsuccessful"
        return _identity(result.stdout.decode("utf-8"), key, not_before, now,
                         expected_slug=expected_slug, expected_id=expected_id)
    except subprocess.TimeoutExpired:
        return None, "cli_timeout"
    except UnicodeError:
        return None, "unexpected_reply"
    except (OSError, subprocess.SubprocessError):
        return None, "cli_unavailable"


def check_independent_slot(source, slot, *, expected_slug, expected_id, not_before, now, run=subprocess.run):
    """Read one operator-pinned credential only. No fallback or public IDs.

    This is deliberately not wired into the existing owner-only pair workflow.
    A trusted caller must independently attest the pinned environment role,
    billing, and the operator's exact assignment before commissioning.
    """
    if (
        slot not in ("01", "02")
        or not isinstance(expected_slug, str)
        or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", expected_slug)
        or not isinstance(expected_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{4,128}", expected_id)
        or (slot == "01") != (expected_slug == "hungle2006")
    ):
        return "invalid_independent_pin"
    return _check_slot(source, slot, expected_slug, expected_id, not_before, now, run)


def check_configured_secondary(source, not_before, now, *, run=subprocess.run):
    """Check only that the existing 02 credential names the exact approved workspace.

    The result is slug-only metadata, not durable workspace ID, environment
    permission, billing evidence, or authority to build/work.
    """
    target = source.get("MODAL_TARGET_02", "")
    if not isinstance(target, str):
        return "invalid_secondary_target"
    parsed = re.fullmatch(r"([a-z0-9][a-z0-9_-]{0,127})/main", target)
    if parsed is None or parsed[1] == "hungle2006":
        return "invalid_secondary_target"
    result = _check_slot(source, "02", parsed[1], None, not_before, now, run)
    return "secondary_target_slug_verified" if result == "verified" else result


def _check_slot(source, slot, expected_slug, expected_id, not_before, now, run):
    if any(stamp.tzinfo is None for stamp in (not_before, now)) or not_before > now:
        return "invalid_time_window"
    key = source.get(f"MODAL_TOKEN_ID_{slot}", "")
    secret = source.get(f"MODAL_TOKEN_SECRET_{slot}", "")
    if not key or not secret:
        return f"missing_credentials_{slot}"
    if not TOKEN_ID.fullmatch(key) or not TOKEN_SECRET.fullmatch(secret):
        return f"credential_format_{slot}"
    identity, reason = _lookup(key, secret, not_before, now, expected_slug=expected_slug,
                               expected_id=expected_id, run=run)
    return "verified" if identity else f"{reason}_{slot}"


def main():
    parser = argparse.ArgumentParser(description="Read-only Modal pair identity check")
    parser.add_argument("--not-before", required=True, metavar="UTC_ISO_TIMESTAMP")
    parser.add_argument("--secondary-target-only", action="store_true")
    options = parser.parse_args()
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", options.not_before):
            raise ValueError
        cutoff = datetime.fromisoformat(options.not_before)
    except ValueError:
        print("HELD: invalid UTC credential creation cutoff.")
        return 2
    check = check_configured_secondary if options.secondary_target_only else check_pair
    result = check(os.environ, cutoff, datetime.now(timezone.utc))
    if result == "secondary_target_slug_verified":
        print("PASS: slot 02 matches the configured workspace slug; no deploy or billing verified.")
        return 0
    if result == "verified":
        print("PASS: two distinct recent credentials for the pinned Modal workspace.")
        return 0
    print(f"HELD: {result}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
