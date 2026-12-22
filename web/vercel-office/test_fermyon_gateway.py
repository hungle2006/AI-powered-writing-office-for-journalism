import unittest
from fermyon_gateway import dispatch, ENDPOINT, SCHEMA, available
from scientific_runtime import EngineProblem

OWNER='00000000-0000-4000-8000-000000000001'
ENV={'VERCEL_ENV':'production','OFFICE_SCIENTIFIC_ENABLED':'1','OFFICE_INTELLIGENCE_OWNER_ID':OWNER,'OFFICE_FERMYON_RANKING_ENDPOINT':ENDPOINT,'OFFICE_FERMYON_RANKING_KEY':'a'*64}
PROJECT={'revision':1,'sources':[{'title':'PRIVATE TITLE','text':'Tree canopy increased by 5 percent.'}]}
REQ={'action':'scientific_receipt_rank_preview','id':'project','revision':1,'parameters':{'query':'tree canopy increased'}}

class FermyonGatewayTests(unittest.TestCase):
    def preview(self):return dispatch(PROJECT,REQ,OWNER,ENV)
    def execute(self, preview, **kwargs):
        return dispatch(PROJECT,{**REQ,'action':'scientific_receipt_rank_execute','consent':True,'approved_sha256':preview['approved_sha256'],'destination':ENDPOINT},OWNER,ENV,**kwargs)
    def test_preview_no_text(self):
        p=self.preview(); self.assertFalse(p['network_used']);self.assertTrue(p['payload']['candidates']);self.assertNotIn('PRIVATE TITLE',str(p));self.assertNotIn('Tree canopy',str(p));self.assertNotIn('tree canopy',str(p))
    def test_consent_and_parity(self):
        p=self.preview(); calls=[]
        def send(body,key):
            calls.append(body); row=body['candidates'][0]
            return {'schema':SCHEMA,'verification':'identity_and_order_only','ranked':[{'evidence_id':row['evidence_id'],'relevance':row['relevance']}],'llm_calls':0,'ai_tokens':0}
        self.assertTrue(self.execute(p,send=send)['network_used']);self.assertEqual(calls,[p['payload']]);
        with self.assertRaises(EngineProblem):self.execute({**p,'approved_sha256':'wrong'},send=send)
        self.assertEqual(len(calls),1)
        with self.assertRaises(EngineProblem):self.execute(p,send=lambda *_: {'schema':SCHEMA})
    def test_owner_scope_and_fixed_destination(self):
        self.assertFalse(available('another',ENV));self.assertFalse(available(OWNER,{**ENV,'VERCEL_ENV':'preview'}));self.assertFalse(available(OWNER,{**ENV,'OFFICE_FERMYON_RANKING_ENDPOINT':'https://example.com'}));
        with self.assertRaises(EngineProblem):dispatch(PROJECT,REQ,'another',ENV)
