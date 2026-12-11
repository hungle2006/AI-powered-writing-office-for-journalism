import unittest
from unittest.mock import patch

from scientific_runtime import EngineProblem
from scientific_tool_runtime import Runtime, prepare


class ScientificToolRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.project={"id":"project-1","revision":2,"draft":"Atlas public test [S1].",
                      "sources":[{"title":"Methods","text":"Atlas public test is a fixture."}]}

    def plan(self, *calls):
        return prepare(self.project,[{"operation":op,"parameters":args} for op,args in calls])

    def test_all_seven_reuse_scientific_runtime(self):
        calls=self.plan(("search",{"query":"public fixture"}),("citation",{"doi":"10.1234/test"}),
                        ("evidence",{"query":"atlas"}),("statistics",{"values":[1,2,3]}),
                        ("knowledge",{"query":"fixture"}),("review",{}),("publication",{}))
        entry={"DOI":"10.1234/test","title":["Public fixture"]}
        runtime=Runtime(self.project,calls,calls["approval_sha256"])
        with patch("scientific_runtime.registry",side_effect=[({"items":[entry]},"0"*64),(entry,"1"*64)]) as registry:
            output=[runtime.run_next(self.project) for _ in range(7)]
            self.assertEqual(registry.call_count,2)
        self.assertEqual([r["operation"] for r in output],
                         ["search","citation","evidence","statistics","knowledge","review","publication"])
        self.assertTrue(all(r["llm_calls"]==0 for r in output))
        self.assertEqual(output[3]["mean"],2)
        self.assertEqual(output[6]["content"],self.project["draft"])
        with self.assertRaises(PermissionError):
            runtime.run_next(self.project)

    def test_no_network_without_exact_owner_facing_plan(self):
        calls=self.plan(("search",{"query":"original public query"}))
        with patch("scientific_runtime.registry") as registry:
            with self.assertRaises(PermissionError):
                Runtime(self.project,calls,"0"*64)
            runtime=Runtime(self.project,calls,calls["approval_sha256"])
            project={**self.project,"draft":"Edited, same revision"}
            with self.assertRaises(PermissionError):
                runtime.run_next(project)
            with self.assertRaises(PermissionError):
                runtime.run_next(self.project)
            registry.assert_not_called()

    def test_data_cannot_enable_raw_network_upload_or_shell(self):
        for op,params in [("search",{"query":"ok","registry":"openalex"}),
                          ("search",{"query":"ok","approved_public_value":"ok"}),
                          ("evidence",{"query":"atlas","pdf_base64":"opaque"}),
                          ("shell",{"command":"anything"})]:
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.plan((op,params))

    def test_upstream_loss_never_replays_or_advances(self):
        calls=self.plan(("search",{"query":"public fixture"}),("review",{}))
        runtime=Runtime(self.project,calls,calls["approval_sha256"])
        with patch("scientific_runtime.registry",side_effect=EngineProblem(503,"unavailable")) as registry:
            with self.assertRaises(EngineProblem):
                runtime.run_next(self.project)
            with self.assertRaises(PermissionError):
                runtime.run_next(self.project)
            registry.assert_called_once()
