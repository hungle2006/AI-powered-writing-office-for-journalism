"""Offline synthetic evaluation; never sends inputs to any external model."""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'web/vercel-office'))
from decision_intelligence import analyze, VERSION


def benchmark():
    cases = json.loads((ROOT / 'tests/decision/requests.json').read_text(encoding="utf-8"))
    rows = []
    for goal, intent, lead in cases:
        start = time.perf_counter()
        decision = analyze(goal)
        rows.append({'intentCorrect': decision['primary'] == intent, 'leadCorrect': decision['lead'] == lead,
                     'workflowValid': len(set(decision['roles'])) == len(decision['roles']) and (len(decision['roles'])==1 or decision['roles'][0] == 'atlas') and lead in decision['roles'],
                     'confidence': decision['confidence'], 'latencyMs': (time.perf_counter()-start)*1000})
    bins = []
    for lo in (0, .5, .7, .8, .9):
        hi = {0:.5, .5:.7, .7:.8, .8:.9, .9:1.01}[lo]
        group = [r for r in rows if lo <= r['confidence'] < hi]
        if group:
            bins.append({'from':lo, 'to':min(1,hi), 'count':len(group),
                         'meanScore':statistics.mean(r['confidence'] for r in group),
                         'accuracy':statistics.mean(r['intentCorrect'] for r in group)})
    latency = sorted(r['latencyMs'] for r in rows)
    return {'version': VERSION, 'evaluation': 'synthetic_local_offline_not_live_acceptance', 'count':len(rows),
            'intentAccuracy':statistics.mean(r['intentCorrect'] for r in rows),
            'agentLeadAccuracy':statistics.mean(r['leadCorrect'] for r in rows),
            'workflowValidity':statistics.mean(r['workflowValid'] for r in rows),
            'latencyMs':{'p50':statistics.median(latency), 'p95':latency[int(.95*(len(latency)-1))]},
            'decisionProviderCalls':0, 'decisionInputTokens':0, 'decisionOutputTokens':0,
            'calibration':{'calibrated':False, 'bins':bins,
                           'diagnosticECE':sum(b['count']/len(rows)*abs(b['accuracy']-b['meanScore']) for b in bins),
                           'limitation':'Heuristic score on authored synthetic cases; no independent held-out calibration or semantic accuracy claim.'},
            'comparisons':{name:{'status':'not_run','reason':'No live inference performed; requires configured model, consent, quota and identical evaluation inputs.'} for name in ('clef','jev','modal','llm_router')},
            'notMeasured':['live_completion_rate','provider_latency','provider_quota','actual_workflow_tokens','model_routing_quality','real_world_error_rate']}

if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('--output', type=Path);args=parser.parse_args()
    result=benchmark();body=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.output:args.output.write_text(body, encoding="utf-8")
    print(body)
    if min(result['intentAccuracy'],result['agentLeadAccuracy'],result['workflowValidity']) < .95:sys.exit(1)
