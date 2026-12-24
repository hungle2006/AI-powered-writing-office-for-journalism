"""Re-evaluate actual typed Clef receipts with the current application selector.
No inference occurs here. Model intent and application role resolution are
reported separately; authored cases are never called real-world ground truth.
"""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'web/vercel-office'));sys.path.insert(0,str(ROOT/'scripts'))
from decision_questions import validate,questions
from decision_analysis import from_model
from decision_intelligence import analyze
from decision_calibration import fit,evaluate,calibrated_probability
from evaluate_decision_suite import run
base=ROOT/'docs/hybrid/benchmarks/p11';dataset=ROOT/'tests/decision/acceptance-v2.json'
cases=json.loads(dataset.read_text(encoding="utf-8"));byid={c['id']:c for c in cases};pred={};records=[];raw_lead_correct=0
for p in sorted(base.glob('clef-??.json')):
 for r in json.loads(p.read_text(encoding="utf-8"))['records']:
  if not r.get('success'):continue
  if r['id'] in pred:raise ValueError('duplicate receipt')
  c=byid[r['id']];clean=validate(r['result']);a=from_model(r['result'],analyze(c['goal']))
  raw_lead_correct+=clean['answers']['lead']['choice']==c['lead']
  pred[r['id']]={'intent':a['primary'],'lead':a['lead'],'roles':a['roles'],'complexity':a['complexity']['level'],
    'confidence':a['confidence'],'review':a['requiresReview'],'probability':a['intentProbabilities'][a['primary']],
    'latencyMs':r['elapsedMs'],'providerCalls':1,'usage':a['usage'],'provenance':'live_provider_receipt'}
(base/'clef-predictions.json').write_text(json.dumps(pred,ensure_ascii=False,indent=2)+'\n')
report=run(cases,pred);report.update(engine='clef-flash',evaluationMode='live_native_model_plus_local_role_policy_on_authored_synthetic_cases',modelSuggestedLeadAccuracy=raw_lead_correct/len(cases),resolvedLeadPolicy='canonical responsibility after model intent; support roles use model noul judgments',datasetSHA256=hashlib.sha256(dataset.read_bytes()).hexdigest(),contractSHA256=hashlib.sha256(json.dumps(questions(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),inputTokens=sum(x['usage'].get('input_tokens',0) for x in pred.values()),outputTokens=sum(x['usage'].get('output_tokens',0) for x in pred.values()),reviewCount=sum(x['review'] for x in pred.values()),applicationGoogleAcceptance=False)
report['comparisonStatus']={'local':'evaluated on same authored challenge set','clef':'108 successful native API receipts; not an authenticated app run','jev':'not_run_paid_approval_required','modal':'not_run_gpu_approval_required','reasoning':'not_run_authenticated_owner_vault_required'}
local=run(cases);accepted=[c for c in cases if analyze(c['goal']).get('clearLocalRule') and analyze(c['goal'])['confidence']>=.75]
report['localComparison']={k:local[k] for k in ('intentAccuracy','leadAccuracy','reviewHandling')}
report['localComparison']['automaticClearRuleCoverage']=len(accepted)/len(cases)
report['localComparison']['automaticClearRuleAccuracy']=sum(analyze(c['goal'])['primary']==c['intent'] for c in accepted)/len(accepted) if accepted else None
report['localComparison']['automaticWrongCases']=[c['id'] for c in accepted if analyze(c['goal'])['primary']!=c['intent']]
rows=[{'id':c['id'],'topProbability':pred[c['id']]['probability'],'correct':pred[c['id']]['intent']==c['intent']} for c in cases if c['id'] in pred]
train=rows[::2];test=rows[1::2];profile=fit(train,'clef-flash',hashlib.sha256(json.dumps(train,sort_keys=True).encode()).hexdigest())
calibrated=[]
for r in test:
 p=calibrated_probability(r['topProbability'],profile,'clef-flash')
 if p is not None:calibrated.append({'topProbability':p,'correct':r['correct']})
profile.update(forEvaluationOnly=True,activationAllowed=False,reason='Authored synthetic population and provider alias, not immutable weights revision; no production calibration claim.')
(base/'calibration-evaluation-only.json').write_text(json.dumps(profile,indent=2)+'\n')
report['calibrationHoldout']={'fitCount':len(train),'holdoutCount':len(test),'appliedHoldoutCount':len(calibrated),'metrics':evaluate(calibrated),'activated':False}
(ROOT/'docs/hybrid/P11_CLEF_EVALUATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('cases','calibration')},ensure_ascii=False,indent=2))
