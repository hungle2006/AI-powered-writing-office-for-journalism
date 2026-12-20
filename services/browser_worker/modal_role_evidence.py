"""Offline Modal 1.7.1 role check; never reads secrets, calls APIs or changes roles."""
import json
import re

from modal_identity import MAX_OUTPUT, TOKEN_ID, _identity

ENVIRONMENT = re.compile(r"[a-z0-9][a-z0-9_-]{0,127}")
PRINCIPAL = re.compile(r"([^\s()]{1,128}) \(([A-Za-z0-9_-]{4,128})\)")


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate property")
        value[key] = item
    return value


def assess_role(identity_text, roles_json, *, pin, lookup, not_before, now):
    """Return a fixed code; both replies must come from a trusted same-token caller.

    The caller supplies lookup provenance from the exact authenticated roles
    request, not the response body or user input. This verifier is deliberately
    not wired to a live client or to the deploy admission path.
    """
    strings = ("workspace_slug", "workspace_id", "environment", "principal_id")
    if (type(pin) is not dict or not all(isinstance(pin.get(k), str) and pin[k] for k in strings)
            or ENVIRONMENT.fullmatch(pin["environment"]) is None
            or type(lookup) is not dict or lookup.get("environment") != pin["environment"]
            or lookup.get("workspace_id") != pin["workspace_id"]
            or not isinstance(lookup.get("token_id"), str) or not TOKEN_ID.fullmatch(lookup["token_id"])
            or not isinstance(identity_text, str) or len(identity_text) > MAX_OUTPUT
            or not isinstance(roles_json, bytes) or not 0 < len(roles_json) <= MAX_OUTPUT
            or getattr(not_before, "tzinfo", None) is None or getattr(now, "tzinfo", None) is None
            or not_before > now):
        return "scope_unverified"
    workspace, _ = _identity(identity_text, lookup["token_id"], not_before, now,
                             expected_slug=pin["workspace_slug"], expected_id=pin["workspace_id"])
    if workspace is None:
        return "identity_unverified"

    labels = {"User:": "users", "Service User:": "service_users"}
    candidates = [(group, line[len(prefix):].strip())
                  for line in identity_text.splitlines() for prefix, group in labels.items()
                  if line.startswith(prefix)]
    if len(candidates) != 1:
        return "principal_unverified"
    group, value = candidates[0]
    principal = PRINCIPAL.fullmatch(value)
    if not principal or principal[2] != pin["principal_id"]:
        return "principal_unverified"
    try:
        roles = json.loads(roles_json.decode("utf-8"), object_pairs_hook=_unique)
        if type(roles) is not dict or set(roles) != set(labels.values()):
            return "roles_unverified"
        if any(type(table) is not dict or any(type(role) is not str for role in table.values())
               for table in roles.values()):
            return "roles_unverified"
    except (ValueError, RecursionError):
        return "roles_unverified"

    return ("contributor_verified" if roles[group].get(principal[1]) == "contributor"
            else "contributor_unverified")
