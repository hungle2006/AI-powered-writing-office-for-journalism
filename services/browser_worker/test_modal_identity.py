from datetime import datetime
from subprocess import CompletedProcess, TimeoutExpired
import unittest

from modal_identity import verify_pair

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
