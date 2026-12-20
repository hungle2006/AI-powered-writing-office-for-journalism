"""Opt-in read-only SDK CLI probe. No CLI entry point, deploy or token replay."""
from datetime import datetime
import os
import re
import subprocess
import sys
import tempfile

from modal_identity import MAX_OUTPUT, TOKEN_ID, TOKEN_SECRET, _identity
from modal_role_evidence import PRINCIPAL, assess_role


def read_slot_role(source, slot, *, pin, approved_target, not_before, now, run=subprocess.run):
    """Use one pair. Read approved_target from trusted slot config, never from the pin."""
    if (slot not in ("01", "02") or type(pin) is not dict or pin.get("environment") != "main"
            or not all(isinstance(pin.get(k), str) for k in ("workspace_slug", "workspace_id", "principal_id"))
            or re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", pin["workspace_slug"]) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{4,128}", pin["workspace_id"]) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{4,128}", pin["principal_id"]) is None
            or (slot == "01") != (pin["workspace_slug"] == "hungle2006")
            or approved_target != f'{pin["workspace_slug"]}/main'
            or any(not isinstance(d, datetime) or d.utcoffset() is None for d in (not_before, now))
            or not_before > now):
        return "scope_unverified"
    key = source.get(f"MODAL_TOKEN_ID_{slot}")
    secret = source.get(f"MODAL_TOKEN_SECRET_{slot}")
    if not isinstance(key, str) or not isinstance(secret, str) or not TOKEN_ID.fullmatch(key) or not TOKEN_SECRET.fullmatch(secret):
        return "credential_unverified"
    try:
        with tempfile.TemporaryDirectory(prefix="modal-role-") as work:
            # Neither the other slot's secrets nor a local Modal profile is inherited.
            env = {"HOME": work, "MODAL_CONFIG_PATH": os.path.join(work, "absent.toml"),
                   "PATH": os.defpath, "TZ": "UTC", "LC_ALL": "C.UTF-8", "TERM": "dumb",
                   "COLUMNS": "200", "NO_COLOR": "1", "MODAL_TOKEN_ID": key, "MODAL_TOKEN_SECRET": secret}

            def read(*command):
                r = run([sys.executable, "-I", "-m", "modal", *command], cwd=work, env=env,
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, timeout=15)
                if r.returncode != 0 or not isinstance(r.stdout, bytes) or not 0 < len(r.stdout) <= MAX_OUTPUT:
                    return None
                return r.stdout

            identity = read("token", "info")
            if identity is None:
                return "identity_unverified"
            identity_text = identity.decode("utf-8")
            workspace, _ = _identity(identity_text, key, not_before, now,
                                     expected_slug=pin["workspace_slug"], expected_id=pin["workspace_id"])
            if workspace is None:
                return "identity_unverified"
            # Avoid reading the role directory unless the identity matches the pinned principal.
            principals = []
            for line in identity_text.splitlines():
                for label in ("User:", "Service User:"):
                    if line.startswith(label):
                        principals.append(PRINCIPAL.fullmatch(line[len(label):].strip()))
            if len(principals) != 1 or principals[0] is None or principals[0][2] != pin["principal_id"]:
                return "principal_unverified"
            roles = read("environment", "roles", "list", "--json", "main")
            if roles is None:
                return "roles_unverified"
        # Never log any replies or user directories.
        return assess_role(identity_text, roles, pin=pin,
                           lookup={"workspace_id":workspace, "environment":"main", "token_id":key},
                           not_before=not_before, now=now)
    except subprocess.TimeoutExpired:
        return "lookup_timeout"
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return "lookup_unavailable"
