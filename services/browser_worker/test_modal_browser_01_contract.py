import ast
import pathlib
import unittest

ROOT=pathlib.Path(__file__).parent


class ModalBrowserContract(unittest.TestCase):
    def test_fixed_private_cpu_only(self):
        tree=ast.parse((ROOT/'modal_browser_01.py').read_text(encoding="utf-8"))
        function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='layout_smoke')
        self.assertEqual(function.args.args,[])
        self.assertEqual(len(function.decorator_list),1)
        call=function.decorator_list[0]
        fields={k.arg:ast.literal_eval(k.value) for k in call.keywords if k.arg!='image'}
        self.assertIsNone(fields['gpu'])
        self.assertEqual(fields['min_containers'],0)
        self.assertEqual(fields['max_containers'],1)
        self.assertEqual(fields['retries'],0)
        self.assertTrue(fields['block_network'])
        self.assertTrue(fields['restrict_modal_access'])
        self.assertFalse(fields['allow_pickle'])
        source=(ROOT/'modal_browser_01.py').read_text(encoding="utf-8")
        self.assertNotIn('page.goto(',source)
        self.assertNotIn('@modal.fastapi_endpoint',source)
        self.assertIn('route.abort()',source)

    def test_commission_targets_isolated_environment(self):
        source=(ROOT/'commission_modal_01.py').read_text(encoding="utf-8")
        self.assertIn('ENVIRONMENT_NAME = "office-browser-01"',source)
        self.assertEqual(source.count('environment_name=ENVIRONMENT_NAME'),2)
        self.assertNotIn('environment_name="main"',source)

    def test_workflow_only_manual_primary_main(self):
        workflow=(ROOT.parents[1]/'.github/workflows/modal-browser-01-commission.yml').read_text(encoding="utf-8")
        for term in ("workflow_dispatch","refs/heads/main","github.actor == github.repository_owner",
                     "github.triggering_actor == github.repository_owner","github.run_attempt == 1",
                     "environment: modal-browser-commissioning","--require-hashes"):
            self.assertIn(term,workflow)
        self.assertNotIn("pull_request:",workflow)
        self.assertNotIn("MODAL_TOKEN_SECRET_02",workflow)
