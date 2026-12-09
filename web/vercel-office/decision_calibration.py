"""Offline calibration with a separate fitting split and explicit provenance.

Provider confidence and P(correct) are different. Calibration applies only to
an exact model revision, protocol and evaluation population, never universally.
"""
import json,math
from decision_questions import PROTOCOL


def fit(rows,model_revision,dataset_digest):
    evaluate(rows)
    if not isinstance(model_revision,str) or not model_revision or len(model_revision)>160 or not isinstance(dataset_digest,str) or len(dataset_digest)!=64:raise ValueError('invalid calibration provenance')
    if len(rows)<30:raise ValueError('at least 30 independent fitting examples required')
    bins=[]
    for low in (0,.2,.4,.6,.8):
        samples=[r for r in rows if low<=r['topProbability']<(low+.2 if low<.8 else 1.000001)]
        if samples:
            bins.append({'low':low,'high':min(1,low+.2),'count':len(samples),
                         'accuracy':sum(bool(r['correct']) for r in samples)/len(samples)})
    return {'protocol':PROTOCOL,'modelRevision':model_revision,'datasetDigest':dataset_digest,
            'method':'held_out_histogram','fitCount':len(rows),'bins':bins}


def calibrated_probability(top_probability,profile,revision):
    if not isinstance(profile,dict) or profile.get('forEvaluationOnly') is True or profile.get('protocol')!=PROTOCOL or profile.get('modelRevision')!=revision or not isinstance(profile.get('datasetDigest'),str) or len(profile['datasetDigest'])!=64:return None
    bins=profile.get('bins',[])
    if not isinstance(bins,list) or len(bins)>10:return None
    for b in bins:
        if (not isinstance(b,dict) or type(b.get('count')) is not int or b['count']<10 or
            any(type(b.get(k)) not in (int,float) or not math.isfinite(b[k]) or not 0<=b[k]<=1 for k in ('low','high','accuracy'))):continue
        if b['low']<=top_probability<=b['high']:return b['accuracy']
    return None


def evaluate(rows):
    if not rows:return {'count':0,'accuracy':None,'ece':None,'brier':None}
    if any(type(r.get('topProbability')) not in (int,float) or not math.isfinite(r['topProbability']) or not 0<=r['topProbability']<=1 or type(r.get('correct')) is not bool for r in rows):raise ValueError('invalid evaluation rows')
    bins=[]
    for i in range(10):
        group=[r for r in rows if i/10<=r['topProbability']<(i+1)/10 or i==9 and r['topProbability']==1]
        if group:bins.append({'count':len(group),'meanProbability':sum(r['topProbability'] for r in group)/len(group),'accuracy':sum(r['correct'] for r in group)/len(group)})
    return {'count':len(rows),'accuracy':sum(r['correct'] for r in rows)/len(rows),
            'ece':sum(b['count']/len(rows)*abs(b['meanProbability']-b['accuracy']) for b in bins),
            'brier':sum((r['topProbability']-r['correct'])**2 for r in rows)/len(rows),'bins':bins}
