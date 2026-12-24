import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).parent


class ModalBrowser02Contract(unittest.TestCase):
    def test_private_cpu_worker_has_no_input_network_or_gpu(self):
        source = (ROOT / "modal_browser_02.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        f = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == "accessibility_smoke")
        self.assertEqual(f.args.args, [])
        fields = {kw.arg: ast.literal_eval(kw.value) for kw in f.decorator_list[0].keywords
                  if kw.arg != "image"}
        self.assertIsNone(fields["gpu"])
        self.assertEqual(fields["min_containers"], 0)
        self.assertEqual(fields["max_containers"], 1)
        self.assertEqual(fields["retries"], 0)
        self.assertTrue(fields["block_network"])
        self.assertTrue(fields["restrict_modal_access"])
        self.assertFalse(fields["allow_pickle"])
        self.assertIn("route.abort()", source)
        self.assertIn('page.keyboard.press("Tab")', source)
        self.assertNotIn("page.goto(", source)
        self.assertNotIn("@modal.fastapi_endpoint", source)

    def test_credentials_and_target_are_isolated(self):
        source = (ROOT / "commission_modal_02.py").read_text(encoding="utf-8")
        self.assertIn('WORKSPACE_SLUG = "leminhhungleminhhung01012006"', source)
        self.assertIn('ENVIRONMENT_NAME = "office-browser-02"', source)
        self.assertNotIn('environment_name="main"', source)
        self.assertIn('expected_slug=WORKSPACE_SLUG', source)
        self.assertIn('args.expected_workspace_sha256 != digest', source)
        workflow = (ROOT.parents[1] / ".github/workflows/modal-browser-02-commission.yml").read_text(encoding="utf-8")
        for term in ("workflow_dispatch", "refs/heads/main", "github.actor == github.repository_owner",
                     "github.triggering_actor == github.repository_owner", "github.run_attempt == 1",
                     "environment: modal-browser-02-commissioning", "--require-hashes",
                     "secrets.MODAL_02_COMMISSION_TOKEN_ID", "secrets.MODAL_02_COMMISSION_TOKEN_SECRET"):
            self.assertIn(term, workflow)
        self.assertNotIn("secrets.MODAL_COMMISSION_TOKEN", workflow)
        self.assertNotIn("pull_request:", workflow)

    def test_receipt_check_is_strict(self):
        tree = ast.parse((ROOT / "modal_browser_02.py").read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "verify_receipt")
        namespace = {"SCHEMA": "office.browser.accessibility-smoke.v1"}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<receipt>", "exec"), namespace)
        verify = namespace["verify_receipt"]
        result = {"schema": namespace["SCHEMA"],
                  "checks": {k: True for k in ("lang_vi", "heading_named", "input_labelled",
                             "button_named", "link_named", "keyboard_order")},
                  "network_used": False, "ai_calls": 0}
        self.assertTrue(verify(result))
        self.assertFalse(verify(dict(result, network_used=True)))
        self.assertFalse(verify(dict(result, ai_calls=False)))
        self.assertFalse(verify(dict(result, checks=dict(result["checks"], keyboard_order=1))))
        self.assertFalse(verify(dict(result, private_data="not allowed")))
