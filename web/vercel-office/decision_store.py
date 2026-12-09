"""Consent-bound decisions, short-lived scoped cache and durable no-replay IDs."""
import hashlib,json
from decision_questions import PROTOCOL


def fingerprint(goal,owner,project,engine,vault,env):
    # Keys and cookies are never included. Approval/configuration changes
    # invalidate reuse, even if a caller keeps the same project and goal.
    from decision_intelligence import VERSION
    config={k:v for k,v in env.items() if k.startswith(('OFFICE_AI_','OFFICE_INTELLIGENCE_','OFFICE_MODAL_','OFFICE_JEV_','OFFICE_DECISION_')) and not any(term in k for term in ('KEY','SECRET','TOKEN'))}
    # Metadata projection supplied by the existing account gateway contains no key.
    return hashlib.sha256(json.dumps([PROTOCOL,VERSION,env.get("VERCEL_GIT_COMMIT_SHA"),owner,project,goal,engine,vault,config],sort_keys=True,ensure_ascii=True).encode()).hexdigest()


def store_context(d,owner,token,bridge,env,clock,account):
    if d.get('save_decision') is not True:return None
    if env.get('OFFICE_DECISIONS_ENABLED')!='1':raise account.Problem(503,'Lưu quyết định chưa được bật')
    req=account.request_id(d);project=d.get('project_id','')
    if project:
        account.request_id({'request_id':project})
        bridge('get',token_hash=token,id=project)
    vault=account.dispatch_account({'action':'ai_account_vault_list'},token,bridge,env,clock)
    digest=fingerprint(d['goal'],owner,project,d['engine'],vault,env)
    args={'token_hash':token,'request_id':req,'project_id':project,'fingerprint':digest,'schema_version':PROTOCOL}
    cached=None
    # Local rules are pinned by code version below. External aliases cannot be
    # cached without a provider-reported immutable revision; default disabled.
    if d['engine']=='local' and d.get('allow_cache') is True:
        cached=bridge('ai_decision_cache',**args).get('decision')
    reserved=bridge('ai_decision_reserve',**args)
    return {'args':args,'cached':cached,'reservation':reserved}


def finish(ctx,result,bridge):
    details=result['intelligence']
    state='needs_review' if details['needsReview'] else 'ready'
    saved=bridge('ai_decision_finish',**ctx['args'],state=state,result=details)
    if saved.get('recorded') is not True:raise ValueError('decision not recorded')
    return {**result,'decisionRecorded':True,'decisionRequestId':ctx['args']['request_id']}


def validate_task_link(d,payload,owner,token,bridge,env,revision,primary,account):
    if not d.get('decision_request_id'):return None
    if env.get('OFFICE_DECISIONS_ENABLED')!='1' or payload['mode']!='task':raise account.Problem(409,'Không thể gắn quyết định với yêu cầu này')
    req=account.request_id({'request_id':d['decision_request_id']})
    item=bridge('ai_decision_get',token_hash=token,request_id=req).get('decision')
    snapshot=(item or {}).get('result') or {};steps=snapshot.get('plan',{}).get('steps',[])
    goal_hash=hashlib.sha256(json.dumps(['office.decision.goal.v2',owner,payload['task'].strip()],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    slot={'provider':primary[0],'model':primary[1],'connection':primary[2]}
    if (len(steps)!=1 or steps[0].get('role')!=payload['role'] or snapshot.get('audit',{}).get('goalHash')!=goal_hash or snapshot.get('audit',{}).get('taskRequestId') not in (None,d['request_id'])
        or steps[0].get('route',{}).get('primary')!=slot or steps[0].get('route',{}).get('revision')!=revision):
        raise account.Problem(409,'Mục tiêu, nhân sự hoặc cấu hình khác quyết định đã lưu; phân tích lại trước khi gửi')
    return {'token_hash':token,'request_id':req,'goal_hash':goal_hash,'role':payload['role'],'primary':slot,'revision':revision}
