"""Fixture subprocesses only. No SDK or network."""
from datetime import timedelta
import subprocess
import unittest
from unittest.mock import Mock

from modal_role_check import read_slot_role
from test_modal_role_evidence import IDENTITY, LOOKUP, NOW, PIN

PAIR = {"MODAL_TOKEN_ID_02": LOOKUP["token_id"], "MODAL_TOKEN_SECRET_02": "as-Fixture0002"}


def run_check(run, *, pin=PIN, source=PAIR, slot="02", approved_target="fixture-space/main"):
    return read_slot_role(source, slot, pin=pin, approved_target=approved_target, not_before=NOW-timedelta(minutes=1), now=NOW, run=run)


def response(text, code=0):
    return subprocess.CompletedProcess([], code, text.encode("utf-8"), None)


class ModalRoleCheck(unittest.TestCase):
    def test_only_two_read_only_commands_with_same_selected_credentials(self):
        class OnlySelected(dict):
            def get(self, key, *args):
                assert key in PAIR
                return super().get(key, *args)

        fixture = Mock(side_effect=[response(IDENTITY),
                                    response('{"users":{"fixture-user":"contributor"},"service_users":{}}')])
        self.assertEqual(run_check(fixture, source=OnlySelected(PAIR)), "contributor_verified")
        self.assertEqual([c.args[0][4:] for c in fixture.call_args_list],
                         [["token","info"],["environment","roles","list","--json","main"]])
        for call in fixture.call_args_list:
            self.assertEqual(call.kwargs["env"]["MODAL_TOKEN_ID"], PAIR["MODAL_TOKEN_ID_02"])
            self.assertEqual(call.kwargs["env"]["MODAL_TOKEN_SECRET"], PAIR["MODAL_TOKEN_SECRET_02"])
            self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
            self.assertEqual(call.kwargs["timeout"], 15)
        self.assertEqual(fixture.call_args_list[0].kwargs["env"], fixture.call_args_list[1].kwargs["env"])

    def test_pin_mismatch_holds_before_roles_and_no_fallback(self):
        for pin, reason in [(dict(PIN, workspace_id="ws-wrong"),"identity_unverified"),
                            (dict(PIN, principal_id="us-wrong"),"principal_unverified"),
                            (dict(PIN, environment="other"),"scope_unverified")]:
            fixture=Mock(return_value=response(IDENTITY))
            self.assertEqual(run_check(fixture,pin=pin),reason)
            self.assertEqual(fixture.call_count,int(reason != "scope_unverified"))
        wrong=Mock()
        self.assertEqual(run_check(wrong,slot="01"),"scope_unverified")
        wrong.assert_not_called()

    def test_secondary_target_mismatch_never_reads_credentials(self):
        for target in ("another-space/main", "fixture-space/other", "", None):
            source = Mock()
            fixture = Mock()
            self.assertEqual(run_check(fixture, source=source, approved_target=target),
                             "scope_unverified")
            source.get.assert_not_called()
            fixture.assert_not_called()

    def test_primary_is_independently_pinned(self):
        primary_identity = IDENTITY.replace("fixture-space", "hungle2006")
        fixture = Mock(side_effect=[response(primary_identity),
                                    response('{"users":{"fixture-user":"contributor"},"service_users":{}}')])
        source = {"MODAL_TOKEN_ID_01": LOOKUP["token_id"], "MODAL_TOKEN_SECRET_01": "as-Fixture0001"}
        self.assertEqual(run_check(fixture, pin=dict(PIN, workspace_slug="hungle2006"), source=source,
                                   slot="01", approved_target="hungle2006/main"), "contributor_verified")

    def test_timeout_roles_error_and_viewer_never_retry(self):
        for second,reason in [
            (subprocess.TimeoutExpired([],15),"lookup_timeout"),
            (response("private provider detail",code=1),"roles_unverified"),
            (response('{"users":{"fixture-user":"viewer"},"service_users":{}}'),"contributor_unverified"),
        ]:
            fixture=Mock(side_effect=[response(IDENTITY),second])
            self.assertEqual(run_check(fixture),reason)
            self.assertEqual(fixture.call_count,2)
