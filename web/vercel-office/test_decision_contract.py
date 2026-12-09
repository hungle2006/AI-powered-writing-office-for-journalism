import copy,json,unittest,math
from decision_questions import questions,validate
from decision_analysis import from_model
from decision_intelligence import analyze
from decision_model_router import load_profiles,rank
from decision_calibration import fit,evaluate,calibrated_probability


def fixture(intent='translation',lead='emma',level=0):
    answers={}
    for k,q in questions().items():
        if q['type']=='choice':
            choice=intent if k=='intent' else lead
            answers[k]={'type':'choice','choice':choice,'confidence':.9,'probabilities':{x:1 if x==choice else 0 for x in q['criteria']}}
        elif q['type']=='score':answers[k]={'type':'score','score':level,'confidence':.9,'probabilities':{str(i):1 if i==level else 0 for i in range(5)}}
        else:answers[k]={'type':'noul','noul':1 if k in ('role_atlas','role_'+lead) else 0}
    return {'model':'test-model-1.2.3','answers':answers,'usage':{'input_tokens':120,'output_tokens':60,'api_key':'NEVER_RETURN'}}

class Contract(unittest.TestCase):
    def test_mixed_contract_and_semantic_authority(self):
        raw=fixture();self.assertEqual(len(questions()),23)
        self.assertNotIn('NEVER_RETURN',str(validate(raw)))
        result=from_model(raw,analyze('Dịch bài viết về dữ liệu và thí nghiệm'))
        self.assertEqual(result['roles'],['atlas','emma']);self.assertEqual(result['primary'],'translation')
        self.assertEqual(result['complexity']['level'],1);self.assertFalse(result['requiresReview'])
    def test_reject_missing_nonfinite_unknown_and_inconsistent(self):
        changes=[lambda r:r['answers'].pop('role_iris'),lambda r:r['answers']['intent'].update(choice='root'),lambda r:r['answers']['complexity'].update(score=3),lambda r:r['answers']['lead'].update(confidence=float('nan')),lambda r:r['answers']['evidence'].update(noul=True),lambda r:r['answers']['intent']['probabilities'].update(translation=.1)]
        for change in changes:
            raw=fixture();change(raw)
            with self.assertRaises(ValueError):validate(raw)
    def test_low_confidence_risk_and_injection(self):
        raw=fixture();raw['answers']['intent']['confidence']=.4
        self.assertTrue(from_model(raw,analyze('Dịch đoạn văn'))['requiresReview'])
        for key in ('ambiguous','injection','highRisk'):
            raw=fixture();raw['answers'][key]['noul']=1;r=from_model(raw,analyze('Dịch đoạn văn'))
            if key=='highRisk':self.assertGreaterEqual(r['complexity']['level'],4)
            else:self.assertTrue(r['requiresReview'])
    def test_one_agent_and_optional_format_handoff(self):
        raw=fixture('planning','atlas');self.assertEqual(from_model(raw,analyze('Lập kế hoạch'))['roles'],['atlas'])
        raw['answers']['formatting']['noul']=.9;raw['answers']['handoff']['noul']=.9
        self.assertEqual(from_model(raw,analyze('Lập kế hoạch'))['roles'],['atlas','luna','iris'])
    def test_router_ranking_capacity_staleness(self):
        now=1796807000
        def profile(model,quality):return {'provider':'Groq','model':model,'revision':'1','verifiedAt':now,'observedAt':now,'sources':['https://console.groq.com/docs/models'],'capabilities':{'translation':quality},'contextWindow':128000,'remainingRequests':10,'vietnameseScore':quality}
        profiles=load_profiles({'OFFICE_AI_MODEL_PROFILES':json.dumps([profile('a',.3),profile('b',.9)])},now)
        route={'primary':{'provider':'Groq','model':'a','connection':'vault-emma-primary'},'fallback':{'provider':'Groq','model':'b','connection':'vault-emma-fallback'}}
        result=rank(route,'emma',analyze('Dịch lời mời'),'Dịch lời mời',profiles)
        self.assertEqual(result['recommendedSlot'],'fallback');self.assertTrue(result['configurationChangeRequired'])
        profiles[('Groq','b')]['remainingRequests']=0
        self.assertEqual(rank(route,'emma',analyze('Dịch lời mời'),'Dịch lời mời',profiles)['recommendedSlot'],'primary')
        profiles[('Groq','a')]['contextWindow']=200
        self.assertIsNone(rank(route,'emma',analyze('Dịch lời mời'),'Dịch lời mời',profiles)['recommended'])
        self.assertEqual(load_profiles({'OFFICE_AI_MODEL_PROFILES':json.dumps([profile('a',.9)])},now+8*86400),{})
    def test_calibration_separate_revision_and_holdout(self):
        train=[{'topProbability':.9,'correct':i<24} for i in range(30)];profile=fit(train,'model-1.2','a'*64)
        self.assertEqual(calibrated_probability(.9,profile,'model-1.2'),.8)
        self.assertIsNone(calibrated_probability(.9,profile,'model-1.3'))
        test=[{'topProbability':.8,'correct':True},{'topProbability':.8,'correct':False}]
        self.assertAlmostEqual(evaluate(test)['brier'],.34);self.assertAlmostEqual(evaluate(test)['ece'],.3)
        with self.assertRaises(ValueError):evaluate([{'topProbability':float('nan'),'correct':True}])
