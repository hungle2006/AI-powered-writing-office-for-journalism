"""Synthetic tests, no SDK, token, credential lookup, or network."""
from datetime import datetime, timedelta, timezone
import json
import unittest

from modal_role_evidence import assess_role

NOW = datetime(2026, 12, 20, 0, tzinfo=timezone.utc)
PIN = {"workspace_slug": "fixture-space", "workspace_id": "ws-fixture",
       "environment": "main", "principal_id": "us-fixture"}
LOOKUP = {"environment": "main", "workspace_id": "ws-fixture", "token_id": "ak-Fixture0001"}
IDENTITY = ("Token: ak-Fixture0001\nWorkspace: fixture-space (ws-fixture)\n"
            "User: fixture-user (us-fixture)\nCreated at: 2026-12-19 23:59:30 UTC\n")
ROLES = {"users": {"fixture-user": "contributor", "someone-else": "viewer"},
         "service_users": {"fixture-user": "viewer"}}


def check(text=IDENTITY, roles=ROLES, *, lookup=LOOKUP, pin=PIN):
    payload = roles if isinstance(roles, bytes) else json.dumps(roles).encode("utf-8")
    return assess_role(text, payload, pin=pin, lookup=lookup, not_before=NOW - timedelta(minutes=1), now=NOW)


class ModalRoleEvidence(unittest.TestCase):
    def test_exact_user_and_service_principals_use_their_own_table(self):
        self.assertEqual(check(), "contributor_verified")
        service_text = IDENTITY.replace("User: fixture-user (us-fixture)", "Service User: fixture-user (su-fixture)")
        service_pin = dict(PIN, principal_id="su-fixture")
        self.assertEqual(check(service_text, pin=service_pin), "contributor_unverified")
        self.assertEqual(check(service_text, {"users":{}, "service_users":{"fixture-user":"contributor"}},
                               pin=service_pin), "contributor_verified")
        self.assertEqual(check(service_text, {"users":{"fixture-user":"contributor"},"service_users":{}},
                               pin=service_pin), "contributor_unverified")

    def test_never_substitute_workspace_environment_or_credential(self):
        for patch in ({"environment":"staging"}, {"workspace_id":"ws-another"}):
            self.assertEqual(check(lookup=dict(LOOKUP, **patch)), "scope_unverified")
        self.assertEqual(check(lookup=dict(LOOKUP, token_id="ak-OtherFixture0002")), "identity_unverified")
        self.assertEqual(check(IDENTITY.replace("fixture-space", "other-space")), "identity_unverified")
        self.assertEqual(check(pin=dict(PIN, principal_id="us-another")), "principal_unverified")

    def test_ambiguous_or_missing_principal_and_malformed_roles_fail_closed(self):
        self.assertEqual(check(IDENTITY + "Service User: other (su-other)\n"), "principal_unverified")
        self.assertEqual(check(IDENTITY.replace("User: fixture-user (us-fixture)\n", "")), "principal_unverified")
        for payload in (b"not JSON", b"\xff", b'{"users":{},"service_users":{}} extra',
                        b'{"users":{"fixture-user":"viewer","fixture-user":"contributor"},"service_users":{}}',
                        b'{"users":{},"users":{},"service_users":{}}',
                        {"users":{"fixture-user":1},"service_users":{}},
                        {"users":{"fixture-user":"contributor"}}):
            self.assertEqual(check(roles=payload), "roles_unverified")
        self.assertEqual(check(roles=b"x" * 16385), "scope_unverified")
        for role in ("viewer", "no-access", "admin", "Contributor"):
            self.assertEqual(check(roles={"users":{"fixture-user":role},"service_users":{}}),
                             "contributor_unverified")


if __name__ == "__main__":
    unittest.main()
