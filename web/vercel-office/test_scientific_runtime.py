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

    def test_advanced_statistics_and_exports(self):
        import base64,io,zipfile
        self.assertEqual(self.invoke("statistics",method="paired_sign",values=[1,2,3,4],paired_values=[2,3,4,5])["p_value"],0.125)
        self.assertAlmostEqual(self.invoke("statistics",method="linear_regression",values=[1,2,3],paired_values=[3,5,7])["slope"],2)
        doc=self.invoke("publication",format="docx")
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(doc["content_base64"]))) as z:
            self.assertIn(b"AI improved scores",z.read("word/document.xml"))
        latex=base64.b64decode(self.invoke("publication",format="latex")["content_base64"]).decode()
        self.assertIn(r"\# Methods",latex)
        with self.assertRaises(EngineProblem):self.invoke("evidence",pdf_base64="invalid")
    def test_openalex_opt_in(self):
        with patch.dict("os.environ",{},clear=True),patch("scientific_runtime.registry") as registry:
            with self.assertRaises(EngineProblem):self.invoke("search",registry="openalex",query="AI",approved_public_value="AI")
            registry.assert_not_called()
        with patch.dict("os.environ",{"OFFICE_OPENALEX_ENABLED":"1","OFFICE_OPENALEX_KEY":"test-key"}),patch("scientific_runtime.registry",return_value=({"results":[{"doi":"https://doi.org/10.1234/test","title":"Study","publication_year":2025,"is_retracted":False}]},"a"*64)):
            r=self.invoke("search",registry="openalex",query="AI",approved_public_value="AI")
            self.assertEqual(r["records"][0]["year"],2025)
            self.assertNotIn("test-key",str(r))
    def test_real_small_pdf_worker(self):
        import base64,os
        if os.name!="posix":self.skipTest("POSIX worker only")
        stream=b"BT /F1 12 Tf 10 50 Td (Scientific evidence) Tj ET"
        objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
        raw=b"%PDF-1.4\n";offsets=[0]
        for i,obj in enumerate(objects,1):
            offsets.append(len(raw));raw+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
        start=len(raw);raw+=b"xref\n0 6\n0000000000 65535 f \n"
        for off in offsets[1:]:raw+=f"{off:010d} 00000 n \n".encode()
        raw+=f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        result=self.invoke("evidence",pdf_base64=base64.b64encode(raw).decode())
        self.assertIn("Scientific evidence",result["pages"][0]["text"])
        self.assertEqual(result["pages"][0]["page"],1)
    def test_role_context_permissions(self):
        from scientific_tools import context,ROLE_TOOLS
        self.assertEqual(len(ROLE_TOOLS),12)
        spec={"id":"fixture","revision":2,"operation":"evidence","query":"AI"}
        self.assertIn("AI improved scores",context("sofia",self.project,spec))
        with self.assertRaises(EngineProblem):context("iris",self.project,spec)
        with self.assertRaises(EngineProblem):context("sofia",self.project,{**spec,"revision":3})

if __name__=="__main__":
    unittest.main()
