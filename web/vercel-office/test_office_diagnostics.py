"""Offline checks for diagnostic redaction and unchanged fallbacks."""
from email.message import Message
import importlib.util
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from office_diagnostics import log_failure, request_diagnostics
from search_gateway import ncbi_lease

PREFIX = "office_failure "
SENSITIVE = "draft text, session cookie and secret provider detail"


def receipt(captured, index=0):
    line = captured.records[index].getMessage()
    if not line.startswith(PREFIX):
        raise AssertionError(line)
    return json.loads(line[len(PREFIX):])


class DiagnosticTests(unittest.TestCase):
    def test_request_ids_are_generated_and_context_is_reset(self):
        @request_diagnostics
        def run(_private_payload):
            log_failure("cloud_post_failed")
            log_failure("account_ledger_unconfirmed")

        with self.assertLogs("office.diagnostics", level="WARNING") as captured:
            run(SENSITIVE)
            run(SENSITIVE)
            log_failure("search_ncbi_release_unconfirmed")
        a, b, c, d, outside = [receipt(captured, i) for i in range(5)]
        self.assertEqual(a["trace_id"], b["trace_id"])
        self.assertEqual(c["trace_id"], d["trace_id"])
        self.assertNotEqual(a["trace_id"], c["trace_id"])
        self.assertRegex(a["trace_id"], r"^[0-9a-f]{32}$")
        self.assertGreaterEqual(a["elapsed_ms"], 0)
        self.assertNotIn("trace_id", outside)
        self.assertNotIn(SENSITIVE, "\n".join(captured.output))
        self.assertEqual(set(a), {"schema", "error_code", "module", "function",
                                  "stage", "trace_id", "elapsed_ms"})

    def test_cloud_keeps_500_body_and_omits_exception_detail(self):
        path = Path(__file__).with_name("api") / "cloud.py"
        spec = importlib.util.spec_from_file_location("diagnostic_test_cloud", path)
        cloud = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cloud)
        body = json.dumps({"action": "status", "input": SENSITIVE}).encode()
        headers = Message()
        for key, value in {"Host": "office.invalid", "Origin": "https://office.invalid",
                           "Content-Type": "application/json", "Content-Length": str(len(body))}.items():
            headers[key] = value
        request = SimpleNamespace(headers=headers, rfile=BytesIO(body), wfile=BytesIO(),
                                  send_response=Mock(), send_header=Mock(), end_headers=Mock())
        with (patch.object(cloud, "dispatch", side_effect=RuntimeError(SENSITIVE)) as dispatch,
              self.assertLogs("office.diagnostics", level="WARNING") as captured):
            cloud.handler.do_POST(request)
        dispatch.assert_called_once()
        request.send_response.assert_called_once_with(500)
        self.assertEqual(json.loads(request.wfile.getvalue()), {"error": "Không hoàn tất thao tác"})
        self.assertEqual(receipt(captured)["error_code"], "cloud_post_failed")
        self.assertNotIn(SENSITIVE, str(captured.output))

    def test_ncbi_release_errors_do_not_retry_or_replace_the_body_error(self):
        body_failure = ValueError("existing operation error")
        bridge = Mock(side_effect=[{"claimed": True}, RuntimeError(SENSITIVE)])
        with self.assertLogs("office.diagnostics", level="WARNING") as captured:
            with self.assertRaises(ValueError) as raised:
                with ncbi_lease(bridge, SENSITIVE, SENSITIVE):
                    raise body_failure
        self.assertIs(raised.exception, body_failure)
        self.assertEqual([call.args[0] for call in bridge.call_args_list],
                         ["ncbi_pmc_lease_claim", "ncbi_pmc_lease_finish"])
        self.assertEqual(receipt(captured)["error_code"], "search_ncbi_release_unconfirmed")
        self.assertNotIn(SENSITIVE, str(captured.output))

    def test_logger_failure_does_not_escape(self):
        with patch("office_diagnostics.LOGGER.warning", side_effect=OSError("sink failed")) as emit:
            log_failure("cloud_post_failed")
        emit.assert_called_once()
