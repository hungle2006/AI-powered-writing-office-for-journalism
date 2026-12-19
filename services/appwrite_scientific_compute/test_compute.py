"""Offline package and statistical parity checks. Never invoke a provider."""
import hashlib
import hmac
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_package

sys.path.insert(0, str(build_package.ROOT / "web/vercel-office"))
import main as adapter
from verify_receipt import UnverifiedReceipt, verified_execution
from office_canonical_json import sha256, utf8
from scientific_runtime import run

NOW = 1797610320
RID = "1" * 32
ENV = {
    "OFFICE_APPWRITE_STATS_FIXTURE_ENABLED": "1",
    "OFFICE_APPWRITE_STATS_FIXTURE_KEY": "2" * 64,
}


def body(name):
    return {"protocol": adapter.PROTOCOL, "fixture": name, "requestId": RID,
            "inputSha256": sha256(adapter.FIXTURES[name])}


def headers(raw, stamp=str(NOW)):
    message = (adapter.PROTOCOL + "\nPOST\n" + adapter.ROUTE + "\n" + stamp + "\n").encode("ascii") + raw
    return {"content-type": "application/json", "x-office-fixture-timestamp": stamp,
            "x-office-fixture-signature": hmac.new(bytes.fromhex(ENV["OFFICE_APPWRITE_STATS_FIXTURE_KEY"]),
                                                  message, hashlib.sha256).hexdigest()}


class Compute(unittest.TestCase):
    def send(self, raw, *, env=ENV, provided=None, method="POST", path=adapter.ROUTE, query=""):
        return adapter.handle(method, path, query, headers(raw) if provided is None else provided,
                              raw, env=env, now=NOW)

    def test_all_ten_results_match_canonical_json(self):
        self.assertEqual(len(adapter.FIXTURES), 10)
        for name, fixture in adapter.FIXTURES.items():
            request = body(name)
            with self.subTest(name=name), patch("socket.socket.connect", side_effect=AssertionError):
                status, response = self.send(utf8(request))
                wanted = run({"revision": None}, {"operation": "statistics",
                                                  "parameters": fixture["parameters"]}, env={})
                self.assertEqual(status, 200)
                self.assertEqual(utf8(response["result"]), utf8(wanted))
                self.assertEqual(response["resultSha256"], sha256(wanted))
                self.assertEqual(response["inputSha256"], request["inputSha256"])
                self.assertEqual(response["requestId"], RID)
                self.assertEqual(response["scope"], "synthetic_fixture_only")
                self.assertEqual(response["label"], fixture["label"])
                self.assertFalse(response["result"]["network_used"])
                self.assertEqual(response["result"]["llm_calls"], 0)

    def test_vietnamese_and_independent_reference_controls(self):
        result = self.send(utf8(body("descriptive")))[1]
        self.assertIn("Mô tả mẫu nhỏ", utf8(result).decode("utf-8"))
        self.assertEqual(result["result"]["mean"], 3.25)
        self.assertAlmostEqual(self.send(utf8(body("fisher_exact")))[1]["result"]["p_value"],
                               0.0027594561852200836, places=15)
        for method, expected in (("holm", [0.04, 0.12, 0.12, 0.20]),
                                 ("benjamini_hochberg", [0.04, 0.05333333333333334,
                                                         0.05333333333333334, 0.20])):
            actual = self.send(utf8(body(method)))[1]["result"]["adjusted_p_values"]
            for x, y in zip(actual, expected):
                self.assertAlmostEqual(x, y, places=14)

    def test_fail_closed_and_rejects_other_routes(self):
        raw = utf8(body("descriptive"))
        for kwargs in ({"env": {}}, {"env": {**ENV, "OFFICE_APPWRITE_STATS_FIXTURE_KEY": "not-set"}}):
            self.assertEqual(self.send(raw, **kwargs), (503, {"error": "fixture_disabled"}))
        self.assertEqual(self.send(raw, path="/health")[0], 404)
        self.assertEqual(self.send(raw, method="GET")[0], 404)
        self.assertEqual(self.send(raw, query="fixture=other")[0], 404)
        self.assertEqual(self.send(raw + b" ", provided=headers(raw))[0], 401)
        self.assertEqual(self.send(raw, provided=headers(raw, str(NOW-61)))[0], 401)
        self.assertEqual(self.send(raw, provided=headers(raw, str(NOW+61)))[0], 401)
        self.assertEqual(self.send(raw, provided={**headers(raw), "content-type": "text/plain"})[0], 415)
        self.assertEqual(self.send(b"x"*513)[0], 413)

    def test_only_signed_fixed_inputs_and_no_error_echo(self):
        base = body("pearson")
        dup = json.dumps(base)[:-1] + ', "fixture":"descriptive"}'
        for raw in (utf8({**base, "dataset": ["dữ liệu riêng"]}),
                    utf8({**base, "fixture": "remote-url"}),
                    utf8({**base, "requestId": "#bad"}), dup.encode(), b"\xff"):
            status, error = self.send(raw)
            self.assertEqual(status, 400)
            self.assertEqual(error, {"error": "invalid_fixture"})
        self.assertEqual(self.send(utf8({**base, "inputSha256": "0"*64}))[0], 409)

    def test_appwrite_entrypoint_uses_raw_binary_and_does_not_log(self):
        raw = utf8(body("descriptive"))
        req = SimpleNamespace(method="POST", path=adapter.ROUTE, query_string="",
                              headers=headers(raw), body_binary=raw)
        with patch.dict(adapter.os.environ, ENV, clear=True), patch.object(adapter.time, "time", return_value=NOW):
            response = adapter.main(SimpleNamespace(req=req, res=SimpleNamespace(json=lambda *args: args)))
        payload, status, response_headers = response
        self.assertEqual(status, 200)
        self.assertEqual(payload["scope"], "synthetic_fixture_only")
        self.assertEqual(response_headers, {"cache-control": "no-store"})

    def test_archive_exact_allowlist_and_deterministic_bytes(self):
        archive = build_package.package()
        self.assertEqual(archive, build_package.package())
        paths = {"main.py": build_package.SERVICE/"main.py"}
        paths.update({"engine/"+name: build_package.ROOT/"web/vercel-office"/name
                      for name in build_package.SOURCE_FILES})
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            self.assertEqual(tar.getnames(), sorted(paths))
            for name, path in paths.items():
                info = tar.getmember(name)
                self.assertTrue(info.isfile())
                self.assertEqual(info.mode, 0o644)
                self.assertEqual(info.mtime, 0)
                self.assertEqual(tar.extractfile(name).read(), Path(path).read_bytes())


    def test_extracted_archive_executes_all_fixtures_without_checkout(self):
        requests = []
        expected = []
        for name, fixture in adapter.FIXTURES.items():
            raw = utf8(body(name))
            requests.append({"path": adapter.ROUTE, "headers": headers(raw), "body": raw.hex()})
            wanted = run({"revision": None}, {"operation": "statistics",
                                              "parameters": fixture["parameters"]}, env={})
            expected.append((body(name), wanted))

        # A clean interpreter cannot borrow engine modules, site packages or
        # PYTHONPATH from the checkout. Block socket creation before import.
        script = '''
import json
from pathlib import Path
import runpy
import socket
import sys
from types import SimpleNamespace
from unittest.mock import patch

env, now, requests = json.load(sys.stdin)
root = Path.cwd()
with patch("socket.socket", side_effect=AssertionError("offline fixture created a socket")):
    function = runpy.run_path(str(root / "main.py"))["main"]
    paths = [Path(sys.modules[name].__file__).resolve() for name in
             ("office_canonical_json", "scientific_runtime", "scientific_search")]
    assert all(path.parent == root / "engine" for path in paths)
    with patch.dict("os.environ", env, clear=True), patch("time.time", return_value=now):
        out = []
        for req in requests:
            ctx = SimpleNamespace(
                req=SimpleNamespace(method="POST", path=req["path"], query_string="",
                                    headers=req["headers"], body_binary=bytes.fromhex(req["body"])),
                res=SimpleNamespace(json=lambda *args: args),
            )
            out.append(function(ctx))
    for name in ("scientific_stats", "scientific_inference"):
        assert Path(sys.modules[name].__file__).resolve().parent == root / "engine"
print(json.dumps(out))
'''
        with tempfile.TemporaryDirectory() as path:
            with tarfile.open(fileobj=io.BytesIO(build_package.package()), mode="r:gz") as tar:
                tar.extractall(path, filter="data")
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", script], cwd=path, env={},
                input=utf8([ENV, NOW, requests]), capture_output=True, timeout=10,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))
        actual = json.loads(completed.stdout)
        self.assertEqual(len(actual), len(expected))
        for (receipt, status, response_headers), (req, wanted) in zip(actual, expected):
            with self.subTest(name=req["fixture"]):
                self.assertEqual(status, 200)
                self.assertEqual(response_headers, {"cache-control": "no-store"})
                self.assertEqual(receipt["requestId"], req["requestId"])
                self.assertEqual(receipt["inputSha256"], req["inputSha256"])
                self.assertEqual(receipt["resultSha256"], sha256(wanted))
                self.assertEqual(utf8(receipt["result"]), utf8(wanted))



class ReceiptVerification(unittest.TestCase):
    function_id = "fixture-function"
    deployment_id = "fixture-deployment"

    def make_execution(self, name="descriptive"):
        req = body(name)
        raw = utf8(req)
        status, result = adapter.handle("POST", adapter.ROUTE, "", headers(raw), raw, env=ENV, now=NOW)
        self.assertEqual(status, 200)
        outer = {
            "$id": "execution-alpha", "resourceType": "functions", "resourceId": self.function_id,
            "trigger": "http", "deploymentId": self.deployment_id, "requestPath": "/v1/parity",
            "requestMethod": "POST", "status": "completed", "responseStatusCode": 200,
            "responseBody": utf8(result).decode("utf-8"), "duration": 0.05,
        }
        return req, outer, result

    def verify(self, req, outer, max_duration_s=15):
        if isinstance(outer, dict):
            outer = utf8(outer)
        return verified_execution(outer, function_id=self.function_id, deployment_id=self.deployment_id,
                                  expected_request=req, max_duration_s=max_duration_s)

    def test_verified_receipts_all_ten_canonical_results(self):
        for name in adapter.FIXTURES:
            with self.subTest(name=name), patch("socket.socket.connect", side_effect=AssertionError):
                req, outer, result = self.make_execution(name)
                outer["requestHeaders"] = [{"name": "x-office-fixture-signature", "value": "private"}]
                outer["logs"] = "private"
                self.assertEqual(self.verify(req, outer), {"providerExecutionId": "execution-alpha", "providerDurationSeconds": 0.05, "receipt": result})

    def test_outside_exact_provider_identity_status_or_route(self):
        req, outer, _ = self.make_execution()
        for edit in ({"deploymentId": "wrong"}, {"resourceId": "wrong"}, {"resourceType": "sites"},
                     {"status": "processing"}, {"status": "failed"}, {"trigger": "schedule"}, {"$id": ""},
                     {"responseStatusCode": 409}, {"responseStatusCode": 200.0},
                     {"requestPath": "/v1/parity?extra=1"}, {"requestMethod": "GET"},
                     {"responseBody": ""}):
            with self.subTest(edit=edit), self.assertRaisesRegex(UnverifiedReceipt, "^unverified_appwrite_fixture_receipt$"):
                self.verify(req, {**outer, **edit})

    def test_duration_is_required_and_bound_to_exact_approved_budget(self):
        req, outer, _ = self.make_execution()
        for duration in (None, True, "0.05", -0.001, 15.001, 30.001):
            with self.subTest(duration=duration), self.assertRaises(UnverifiedReceipt):
                self.verify(req, {**outer, "duration": duration})
        for limit in (True, 0, 15.0, 31, "15"):
            with self.subTest(limit=limit), self.assertRaises(UnverifiedReceipt):
                self.verify(req, outer, max_duration_s=limit)
        body = utf8(outer)
        for invalid in (b"NaN", b"Infinity", b"1e309"):
            with self.subTest(invalid=invalid), self.assertRaises(UnverifiedReceipt):
                self.verify(req, body.replace(b'"duration":0.05', b'"duration":' + invalid))
        self.assertEqual(self.verify(req, {**outer, "duration": 0})["providerDurationSeconds"], 0)
        self.assertEqual(self.verify(req, {**outer, "duration": 15})["providerDurationSeconds"], 15)
        self.assertEqual(self.verify(req, {**outer, "duration": 30}, 30)["providerDurationSeconds"], 30)

    def test_held_on_mismatched_receipt_envelope(self):
        req, outer, result = self.make_execution()
        for edit in ({"protocol": "other"}, {"scope": "production"}, {"label": "other"},
                     {"fixture": "pearson"}, {"requestId": "4"*32}, {"inputSha256": "3"*64},
                     {"not_expected": "value"}, {"resultSha256": "f"*64}):
            with self.subTest(edit=edit), self.assertRaises(UnverifiedReceipt):
                self.verify(req, {**outer, "responseBody": utf8({**result, **edit}).decode()})

    def test_changed_result_and_recomputed_hash_still_rejected(self):
        req, outer, receipt = self.make_execution()
        for changes in ({"mean": 5.25}, {"n": 4.0}, {"network_used": True}, {"llm_calls": 1}):
            with self.subTest(changes=changes), self.assertRaises(UnverifiedReceipt):
                result = {**receipt["result"], **changes}
                modified = {**receipt, "result": result, "resultSha256": sha256(result)}
                self.verify(req, {**outer, "responseBody": utf8(modified).decode()})

    def test_bounded_strict_json_and_expected_request(self):
        req, outer, receipt = self.make_execution()
        duplicate_outer = utf8(outer)[:-1] + b',"status":"completed"}'
        duplicate_inner = utf8(receipt).decode()[:-1] + ',"scope":"synthetic_fixture_only"}'
        for candidate in (b"{}" + b" "*32768, b"\xff", duplicate_outer, b"[]",
                          {**outer, "responseBody": "{}" + " "*8192}, {**outer, "responseBody": duplicate_inner}):
            with self.subTest(kind=type(candidate)), self.assertRaises(UnverifiedReceipt):
                self.verify(req, candidate)
        for change in ({"inputSha256": "0"*64}, {"fixture": []}, {"ownerId": "unapproved"}):
            with self.subTest(change=change), self.assertRaises(UnverifiedReceipt):
                self.verify({**req, **change}, outer)


if __name__ == "__main__":
    unittest.main()
