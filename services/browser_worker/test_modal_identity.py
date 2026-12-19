from datetime import datetime
from subprocess import CompletedProcess, TimeoutExpired
import unittest

from modal_identity import check_configured_secondary, check_independent_slot, check_pair


def verify_pair(*args, **kwargs):
    return check_pair(*args, **kwargs) == 'verified'

NOW = datetime.fromisoformat("2026-12-19T15:00:00Z")
CUTOFF = datetime.fromisoformat("2026-12-19T13:00:00Z")
PAIRS = {
    "MODAL_TOKEN_ID_01": "ak-fixture-token-A", "MODAL_TOKEN_SECRET_01": "as-fixture-secret-A",
    "MODAL_TOKEN_ID_02": "ak-fixture-token-B", "MODAL_TOKEN_SECRET_02": "as-fixture-secret-B",
    "MODAL_SERVER_URL": "discarded", "MODAL_ACCESS_TOKEN": "discarded",
}


def fake(records, *, calls=None):
    def run(command, *, env, cwd, timeout, **kwargs):
        if calls is not None:
            calls.append(command)
        assert command[1:] == ["-I", "-m", "modal", "token", "info"]
        assert env["HOME"] == cwd and "MODAL_SERVER_URL" not in env and "MODAL_ACCESS_TOKEN" not in env
        assert timeout == 20
        token = env["MODAL_TOKEN_ID"]
        slot = "01" if token.endswith("A") else "02"
        assert env["MODAL_TOKEN_SECRET"] == PAIRS[f"MODAL_TOKEN_SECRET_{slot}"]
        meta = records.get(token, {})
        if meta.get("timeout"):
            raise TimeoutExpired(command, timeout)
        stdout = f"Token: {token}\nWorkspace: hungle2006 (workspace-x)\nCreated at: 2026-12-19 13:01:00 UTC\n"
        for old, new in meta.get("replace", ()):
            stdout = stdout.replace(old, new)
        return CompletedProcess(command, meta.get("code", 0), stdout.encode())
    return run


class ModalIdentityTests(unittest.TestCase):
    def test_independent_slot_looks_up_only_its_pinned_pair(self):
        class Source(dict):
            def get(self, key, default=None):
                self_key = ("MODAL_TOKEN_ID_02", "MODAL_TOKEN_SECRET_02")
                assert key in self_key, "unselected credential was read"
                return super().get(key, default)

        args = dict(expected_slug="secondary-fixture", expected_id="workspace-y",
                    not_before=CUTOFF, now=NOW)
        second = PAIRS["MODAL_TOKEN_ID_02"]
        records = {second: {"replace": [("hungle2006 (workspace-x)", "secondary-fixture (workspace-y)")]}}
        calls = []
        run = fake(records, calls=calls)
        self.assertEqual(check_independent_slot(Source(PAIRS), "02", **args, run=run), "verified")
        self.assertEqual(len(calls), 1)
        self.assertEqual(check_independent_slot(Source(PAIRS), "02", **{**args, "expected_id": "workspace-z"}, run=run),
                         "workspace_not_expected_02")
        self.assertEqual(len(calls), 2)
        for bad in ({"expected_slug": "hungle2006"}, {"expected_id": ""}, {"expected_slug": "https://invalid"}):
            self.assertEqual(check_independent_slot(Source(PAIRS), "02", **{**args, **bad}, run=run),
                             "invalid_independent_pin")
        self.assertEqual(len(calls), 2)

    def test_configured_secondary_is_slug_only_and_has_no_primary_secret_access(self):
        class Source(dict):
            def get(self, key, default=None):
                assert key in {"MODAL_TARGET_02", "MODAL_TOKEN_ID_02", "MODAL_TOKEN_SECRET_02"}
                return super().get(key, default)

        source = Source({**PAIRS, "MODAL_TARGET_02": "secondary-fixture/main"})
        second = PAIRS["MODAL_TOKEN_ID_02"]
        records = {second: {"replace": [("hungle2006 (workspace-x)", "secondary-fixture (workspace-y)")]}}
        calls = []
        run = fake(records, calls=calls)
        self.assertEqual(check_configured_secondary(source, CUTOFF, NOW, run=run), "secondary_target_slug_verified")
        self.assertEqual(len(calls), 1)
        for target in ("", "hungle2006/main", "secondary-fixture/other", "https://modal.com/apps/secondary-fixture/main"):
            self.assertEqual(check_configured_secondary(Source({**source, "MODAL_TARGET_02": target}), CUTOFF, NOW, run=run),
                             "invalid_secondary_target")
        self.assertEqual(len(calls), 1)
        self.assertEqual(check_configured_secondary(source, CUTOFF, NOW, run=fake({}, calls=calls)),
                         "workspace_not_expected_02")

    def test_pair_matches_distinct_tokens_and_one_workspace(self):
        calls = []
        self.assertTrue(verify_pair(PAIRS, CUTOFF, NOW, run=fake({}, calls=calls)))
        self.assertEqual(len(calls), 2)

    def test_wrong_workspace_slug_or_different_id_is_held(self):
        for replacement in ("other (workspace-x)", "hungle2006 (workspace-y)"):
            with self.subTest(replacement=replacement):
                self.assertFalse(verify_pair(PAIRS, CUTOFF, NOW, run=fake({
                    PAIRS["MODAL_TOKEN_ID_02"]: {"replace": [("hungle2006 (workspace-x)", replacement)]}
                })))

    def test_old_or_future_creation_mismatched_token_or_ambiguous_output_is_held(self):
        for original, replacement in (
            ("13:01:00", "12:59:59"), ("13:01:00", "15:00:01"),
            ("13:01:00 UTC", "13:01:00 ICT"),
            ("Token: ak-fixture-token-A", "Token: ak-other-token"),
            ("Workspace: hungle2006 (workspace-x)",
             "Workspace: hungle2006 (workspace-x)\nWorkspace: other (workspace-x)"),
        ):
            with self.subTest(replacement=replacement):
                calls = []
                self.assertFalse(verify_pair(PAIRS, CUTOFF, NOW, run=fake({
                    PAIRS["MODAL_TOKEN_ID_01"]: {"replace": [(original, replacement)]}
                }, calls=calls)))
                self.assertEqual(len(calls), 1)

    def test_missing_or_reused_credentials_do_not_call_modal(self):
        for bad in ({"MODAL_TOKEN_SECRET_02": ""}, {"MODAL_TOKEN_ID_02": PAIRS["MODAL_TOKEN_ID_01"]},
                    {"MODAL_TOKEN_SECRET_02": PAIRS["MODAL_TOKEN_SECRET_01"]}):
            calls = []
            self.assertFalse(verify_pair({**PAIRS, **bad}, CUTOFF, NOW, run=fake({}, calls=calls)))
            self.assertEqual(calls, [])

    def test_failure_or_timeout_does_not_retry_or_contact_second_slot(self):
        for err in ({"timeout": True}, {"code": 1}):
            calls = []
            self.assertFalse(verify_pair(PAIRS, CUTOFF, NOW, run=fake({
                PAIRS["MODAL_TOKEN_ID_01"]: err,
            }, calls=calls)))
            self.assertEqual(len(calls), 1)

    def test_diagnostics_distinguish_preflight_and_slot_failures(self):
        for updates, expected in (
            ({"MODAL_TOKEN_SECRET_02": ""}, "missing_credentials_02"),
            ({"MODAL_TOKEN_SECRET_02": " wrong "}, "credential_format_02"),
            ({"MODAL_TOKEN_ID_02": PAIRS["MODAL_TOKEN_ID_01"]}, "duplicate_token_id"),
            ({"MODAL_TOKEN_SECRET_02": PAIRS["MODAL_TOKEN_SECRET_01"]}, "duplicate_token_secret"),
        ):
            calls = []
            self.assertEqual(check_pair({**PAIRS, **updates}, CUTOFF, NOW, run=fake({}, calls=calls)), expected)
            self.assertEqual(calls, [])
        for options, expected in (
            ({"timeout": True}, "cli_timeout_01"),
            ({"code": 1}, "cli_unsuccessful_01"),
            ({"replace": [("hungle2006", "other")]}, "workspace_not_expected_01"),
            ({"replace": [("13:01:00", "12:59:59")]}, "creation_outside_window_01"),
            ({"replace": [("13:01:00 UTC", "13:01:00 ICT")]}, "creation_unavailable_01"),
            ({"replace": [("Workspace: ", "Other: ")]}, "unexpected_reply_01"),
        ):
            calls = []
            self.assertEqual(check_pair(PAIRS, CUTOFF, NOW, run=fake({
                PAIRS["MODAL_TOKEN_ID_01"]: options,
            }, calls=calls)), expected)
            self.assertEqual(len(calls), 1)

    def test_bad_response_never_copies_identity_text_into_report(self):
        token = PAIRS["MODAL_TOKEN_ID_01"]
        scenario = {"replace": [("Workspace: hungle2006", "Workspace: " + PAIRS["MODAL_TOKEN_SECRET_02"])]}
        self.assertEqual(check_pair(PAIRS, CUTOFF, NOW, run=fake({token: scenario})),
                         "workspace_not_expected_01")
