"""Rank only owner-configured, policy-approved models using attributed metadata.

No provider key is loaded here. Unknown limits and quality are never fabricated.
An alternative is advisory until the owner updates the role's primary slot;
the existing workflow's revision/connection checks remain authoritative.
"""
import json,math
from token_policy import output_budget

MAX_AGE=7*86400
CAPABILITIES={'writing':'writing','editing':'editing','translation':'translation','coding':'coding',
              'science':'research','research':'research','data':'analysis','journalism':'writing',
              'verification':'verification','planning':'reasoning','general':'reasoning'}


def load_profiles(env,now):
    try:
        raw=json.loads(env.get('OFFICE_AI_MODEL_PROFILES','[]'))
        if not isinstance(raw,list) or len(raw)>100:raise ValueError()
        out={}
        for x in raw:
            if not isinstance(x,dict) or not all(isinstance(x.get(k),str) and 0<len(x[k])<=200 for k in ('provider','model','revision')):raise ValueError()
            # Only operator-attributed, fresh records affect ranking. A model
            # listing or an API key alone does not establish capability or price.
            if type(x.get('verifiedAt')) is not int or not 0<=now-x['verifiedAt']<=MAX_AGE:continue
            sources=x.get('sources')
            if not isinstance(sources,list) or not sources or len(sources)>8 or not all(isinstance(u,str) and u.startswith('https://') and len(u)<=1000 for u in sources):continue
            clean={k:x[k] for k in ('provider','model','revision','verifiedAt','sources')}
            for key in ('contextWindow','maxOutputTokens','rateLimitRPM','remainingTokens','remainingRequests','latencyMs','inputCostPerMillion','outputCostPerMillion','vietnameseScore'):
                v=x.get(key)
                if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):raise ValueError()
                clean[key]=v
            caps=x.get('capabilities',{})
            if not isinstance(caps,dict) or not all(isinstance(k,str) and type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for k,v in caps.items()):raise ValueError()
            clean['capabilities']=caps
            # Rate/quota observations become stale quickly, independently of
            # static specifications. A reset timestamp never grants entitlement.
            observed=x.get('observedAt')
            if type(observed) is not int or not 0<=now-observed<=60:
                for k in ('remainingTokens','remainingRequests'):clean[k]=None
            clean['observedAt']=observed
            out[(x['provider'],x['model'])]=clean
        return out
    except (ValueError,TypeError):
        return {}


def rank(route,role,analysis,goal,profiles):
    candidates=[];capability=CAPABILITIES[analysis['primary']]
    # Conservative planning estimate is labelled, never reported as billed usage.
    input_estimate=len(goal.encode('utf-8'))+2000
    for name in ('primary','fallback'):
        slot=route.get(name)
        if not slot:continue
        profile=profiles.get((slot['provider'],slot['model']))
        ceiling,policy=output_budget(slot['provider'],slot['model'],role,'Workflow handoff\n'+goal,'task')
        reasons=[];blocked=[];score=0.05 if name=='primary' else 0
        if profile:
            context=profile['contextWindow'];maxout=profile['maxOutputTokens']
            if context is not None and context<input_estimate+ceiling:blocked.append('context_window_insufficient')
            if maxout is not None and maxout<ceiling:blocked.append('output_ceiling_insufficient')
            if profile['remainingRequests'] is not None and profile['remainingRequests']<1:blocked.append('observed_quota_exhausted')
            if profile['remainingTokens'] is not None and profile['remainingTokens']<input_estimate+ceiling:blocked.append('observed_token_quota_insufficient')
            if profile['rateLimitRPM']==0:blocked.append('rate_limit_zero')
            caps=profile['capabilities']
            quality=caps.get(capability)
            if quality is not None:score+=quality*.5;reasons.append(capability)
            if analysis['complexity']['level']>=3 and caps.get('reasoning') is not None:score+=caps['reasoning']*.2;reasons.append('reasoning')
            if profile['vietnameseScore'] is not None:
                if profile['vietnameseScore']>1:blocked.append('invalid_language_score')
                else:score+=profile['vietnameseScore']*.15;reasons.append('vietnamese_evaluation')
            if profile['latencyMs'] is not None:score+=.075/(1+profile['latencyMs']/1000);reasons.append('observed_latency')
            costs=(profile['inputCostPerMillion'],profile['outputCostPerMillion'])
            estimated_cost=(input_estimate*costs[0]+ceiling*costs[1])/1000000 if all(v is not None for v in costs) else None
            if estimated_cost is not None:score+=.075/(1+estimated_cost);reasons.append('attributed_cost_estimate')
        else:
            estimated_cost=None;reasons.append('capabilities_not_verified_primary_preference_only')
        candidates.append({'slot':name,'connection':slot,'eligible':not blocked,'score':round(score,6),
                           'reasons':reasons,'blockedReasons':blocked,'profile':profile,
                           'inputTokenEstimate':input_estimate,'outputTokenCeiling':ceiling,
                           'estimatedCost':estimated_cost,'tokenPolicy':policy})
    ranked=sorted(candidates,key=lambda x:(x['eligible'],x['score'],x['slot']=='primary'),reverse=True)
    best=next((x for x in ranked if x['eligible']),None)
    return {'candidates':ranked,'recommendedSlot':best['slot'] if best else None,
            'recommended':best['connection'] if best else None,
            'configurationChangeRequired':bool(best and best['slot']!='primary'),
            'policy':'advisory_only_reconfigure_and_reapprove_before_execution',
            'reason':'ranked_attributed_metadata' if any(c['profile'] for c in ranked) else 'unverified_capabilities',
            'confidenceInRanking':'measured_metadata' if best and best['profile'] else 'unknown'}
