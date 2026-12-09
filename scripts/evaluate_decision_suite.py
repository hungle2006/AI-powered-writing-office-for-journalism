"""Evaluate local or supplied recorded predictions on the same challenge set.

No network calls, credentials or inference claims are made by this report tool.
External records require explicit provenance; missing predictions are counted.
"""
import argparse,json,sys,time,math,hashlib,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'web/vercel-office'))
from decision_intelligence import analyze,VERSION
from decision_calibration import evaluate


def run(cases,predictions=None):
    rows=[];latencies=[]
    for case in cases:
        start=time.perf_counter()
        if predictions is None:
            a=analyze(case['goal']);r={'intent':a['primary'],'lead':a['lead'],'roles':a['roles'],
                'review':a['confidence']<.75 or a['injectionWarning'],'probability':None,'providerCalls':0,'usage':{},'provenance':'local_rules'}
            latency=(time.perf_counter()-start)*1000
        else:
            r=predictions.get(case['id']);latency=r.get('latencyMs') if isinstance(r,dict) else None
        if not r:
            rows.append({'id':case['id'],'missing':True,'intentCorrect':False,'leadCorrect':False,'workflowValid':False,'reviewCorrect':False});continue
        if predictions is not None and r.get('provenance') not in ('live_provider_receipt','fixture_replay','imported_unverified'):
            raise ValueError('external prediction requires provenance')
        if type(latency) in (int,float) and math.isfinite(latency) and latency>=0:latencies.append(latency)
        roles=r.get('roles',[])
        rows.append({'id':case['id'],'missing':False,'intentCorrect':r.get('intent')==case['intent'],
                     'leadCorrect':r.get('lead')==case['lead'],
                     'workflowValid':isinstance(roles,list) and bool(roles) and len(set(roles))==len(roles) and r.get('lead') in roles,
                     'reviewCorrect':not case.get('requiresReview') or r.get('review') is True,
                     'topProbability':r.get('probability'),'correct':r.get('intent')==case['intent'],
                     'providerCalls':r.get('providerCalls'),'usage':r.get('usage'),
                     'provenance':r.get('provenance')})
    probability_rows=[{'topProbability':r['topProbability'],'correct':r['correct']} for r in rows if type(r.get('topProbability')) in (int,float) and math.isfinite(r['topProbability']) and 0<=r['topProbability']<=1]
    metric=lambda key:sum(bool(r.get(key)) for r in rows)/len(rows)
    return {'schema':'office.decision.evaluation.v2','engine':'local' if predictions is None else 'imported_predictions',
            'evaluationMode':'authored_synthetic_challenge_not_live_acceptance' if predictions is None else 'external_provenance_requires_independent_verification',
            'version':VERSION,'count':len(rows),'missing':sum(r['missing'] for r in rows),
            'intentAccuracy':metric('intentCorrect'),'leadAccuracy':metric('leadCorrect'),'workflowValidity':metric('workflowValid'),
            'reviewHandling':metric('reviewCorrect'),
            'latencyMs':{'p50':statistics.median(latencies),'p95':sorted(latencies)[int(.95*(len(latencies)-1))]} if latencies else None,
            'calibration':evaluate(probability_rows),
            'providerCalls':sum(r['providerCalls'] for r in rows) if all(type(r.get('providerCalls')) is int for r in rows) else None,
            'wrongCases':[r['id'] for r in rows if not r['intentCorrect']],
            'comparisonStatus':{name:'no_live_predictions' for name in ('clef','jev','modal','reasoning')},'cases':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',type=Path,default=ROOT/'tests/decision/acceptance-v2.json');p.add_argument('--predictions',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    cases=json.loads(a.dataset.read_text());predictions=json.loads(a.predictions.read_text()) if a.predictions else None
    result=run(cases,predictions);result['datasetSHA256']=hashlib.sha256(a.dataset.read_bytes()).hexdigest()
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},ensure_ascii=False,indent=2))
