import ast
import copy
from pathlib import Path
import unittest
from fastapi.testclient import TestClient

from coordinator import create_app, EXPECTED, MAX_BODY

KEY = "x" * 40
AUTH = {"Authorization": "Bearer " + KEY}


class ReceiptCoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(KEY))

    def test_health_separates_coordinator_from_live_browser(self):
        self.assertEqual(self.client.get("/health").json(),
                         {"ready": False, "busy": False, "role": "receipt-coordinator",
                          "coordinator_ready": True})
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertEqual(self.client.post("/browse", json={"url": "https://example.com"}).status_code, 503)

    def test_disabled_and_bad_auth_are_fail_closed(self):
        for key in ("", "short", "x" * 32 + " "):
            client = TestClient(create_app(key))
            self.assertFalse(client.get("/health").json()["coordinator_ready"])
            self.assertEqual(client.post("/validate-layout-receipt", json=EXPECTED, headers=AUTH).status_code, 503)
        self.assertEqual(self.client.post("/validate-layout-receipt", json=EXPECTED).status_code, 401)
        self.assertEqual(self.client.post("/validate-layout-receipt", json=EXPECTED,
                                         headers={"Authorization": "Bearer wrong"}).status_code, 401)

    def test_exact_receipt_without_false_provenance_claim(self):
        response = self.client.post("/validate-layout-receipt", json=EXPECTED, headers=AUTH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"schema": EXPECTED["schema"], "contract_valid": True,
                                           "provenance_verified": False})

    def test_mutations_and_arbitrary_fields_rejected(self):
        for field, value in (("network_used", True), ("ai_calls", 1), ("ai_calls", False),
                             ("schema", "other"), ("user_payload", "not allowed")):
            receipt = dict(EXPECTED, **{field: value})
            self.assertEqual(self.client.post("/validate-layout-receipt", json=receipt, headers=AUTH).status_code, 422)
        receipt = copy.deepcopy(EXPECTED)
        receipt["rows"][0]["heading_visible"] = 1
        self.assertEqual(self.client.post("/validate-layout-receipt", json=receipt, headers=AUTH).status_code, 422)

    def test_bad_json_and_oversize_rejected(self):
        headers = {**AUTH, "Content-Type": "application/json"}
        for body in (b"{", b'{"a":1,"a":2}', b'{"a":NaN}'):
            self.assertEqual(self.client.post("/validate-layout-receipt", content=body, headers=headers).status_code, 400)
        self.assertEqual(self.client.post("/validate-layout-receipt", content=b"x" * (MAX_BODY + 1),
                                         headers=headers).status_code, 413)
        self.assertEqual(self.client.post("/validate-layout-receipt", content=b"{}", headers=AUTH).status_code, 415)

    def test_no_browser_or_outbound_dependencies(self):
        root = Path(__file__).parent
        tree = ast.parse((root / "coordinator.py").read_text(encoding="utf-8"))
        imports = {alias.name for node in ast.walk(tree)
                   if isinstance(node, ast.Import) for alias in node.names}
        imports.update(node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom))
        self.assertEqual(imports, {"asyncio", "json", "os", "secrets", "fastapi", "uvicorn"})
        self.assertNotIn("playwright", (root / "requirements-coordinator.txt").read_text(encoding="utf-8"))
        self.assertNotIn("chromium", (root / "Dockerfile.coordinator").read_text(encoding="utf-8"))
