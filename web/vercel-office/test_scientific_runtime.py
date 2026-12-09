import unittest
from unittest.mock import patch
from scientific_runtime import run, EngineProblem

class ScientificRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.project={"revision":2,"sources":[{"title":"Study","text":"AI improved scores. Other results were mixed."}],
                      "draft":"# Methods\nAI improved scores [S1]. Unknown [S9]."}
    def invoke(self, operation, **parameters):
        result=run(self.project,{"operation":operation,"parameters":parameters})
        self.assertEqual(result["llm_calls"],0)
        self.assertEqual(result["ai_tokens"],0)
        return result
    def test_evidence_and_knowledge(self):
        for op in ("evidence","knowledge"):
            hit=self.invoke(op,query="AI scores")["matches"][0]
            self.assertEqual(hit["text"],self.project["sources"][0]["text"][hit["start"]:hit["end"]])
            self.assertEqual(hit["source_id"],"S1")
    def test_stats(self):
        r=self.invoke("statistics",values=[1,2,3])
        self.assertEqual(r["mean"],2)
        self.assertEqual(r["sample_sd"],1)
        for values in ([True,2],[float("nan"),2],[1],[10**400,2]):
            with self.assertRaises(EngineProblem):
                self.invoke("statistics",values=values)
    def test_search_consent_and_dedup(self):
        with patch("scientific_runtime.registry") as registry:
            with self.assertRaises(EngineProblem):
                self.invoke("search",query="AI")
            registry.assert_not_called()
            item={"DOI":"10.1234/test","title":["Study"]}
            registry.return_value=({"items":[item,item]},"a"*64)
            r=self.invoke("search",query="AI",approved_public_value="AI")
            self.assertEqual(len(r["records"]),1)
            self.assertTrue(r["network_used"])
    def test_citation_mismatch(self):
        with patch("scientific_runtime.registry",return_value=({"DOI":"10.1234/other","title":["Study"]},"a"*64)):
            with self.assertRaises(EngineProblem):
                self.invoke("citation",doi="10.1234/test",approved_public_value="10.1234/test")
    def test_review_and_export(self):
        self.assertEqual(self.invoke("review")["checks"]["unknown_source_ids"],["S9"])
        self.assertEqual(self.invoke("publication")["content"],self.project["draft"])
    def test_unknown_operation(self):
        with self.assertRaises(EngineProblem):
            self.invoke("shell")

if __name__=="__main__":
    unittest.main()
