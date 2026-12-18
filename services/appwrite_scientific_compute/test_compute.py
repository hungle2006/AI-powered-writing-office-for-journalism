"""Offline package and statistical parity checks. Never invoke a provider."""
import hashlib
import hmac
import io
import json
from pathlib import Path
import sys
import tarfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_package

sys.path.insert(0, str(build_package.ROOT / "web/vercel-office"))
import main as adapter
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


if __name__ == "__main__":
    unittest.main()
