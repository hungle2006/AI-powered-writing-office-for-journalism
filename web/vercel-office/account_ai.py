"""Account-bound AI execution via the existing same-origin Cloud gateway.
Disabled unless explicit allowlist, expiring free approval and D1 reservations are ready.
"""
import os,json,re,time,uuid,hashlib,secrets,sys
import workflow_account
import decision_engine
import live_ai
from harness_performance import span
from office_diagnostics import log_failure
from provider_policy import LEGACY,POLICY_KEYS,enabled_providers,test_providers,valid_model,task_model_allowed
class Problem(Exception):
 def __init__(self,status,message):super().__init__(message);self.status=status
def owner_for(bridge,token):
 r=bridge("status",token_hash=token)
 u=r.get("user") if isinstance(r,dict) else None
 if not isinstance(u,dict) or not isinstance(u.get("id"),str):raise Problem(401,"Cần đăng nhập")
 try:return str(uuid.UUID(u["id"]))
 except ValueError:raise Problem(401,"Phiên đăng nhập không hợp lệ") from None
def configuration(env,owner,now,mode="task"):
 """Local policy diagnostics only: never probe keys or return their names/values."""
 if env.get("OFFICE_AI_ACCOUNT_ENABLED")!="1":return None,"account_disabled","AI theo tài khoản chưa được bật"
 try:owners={str(uuid.UUID(x.strip())) for x in env.get("OFFICE_AI_ACCOUNT_OWNERS","").split(",") if x.strip()}
 except ValueError:raise Problem(503,"Danh sách tài khoản chưa hợp lệ") from None
 if owner not in owners:raise Problem(403,"Tài khoản chưa được cấp quyền AI")
 try:
  entries=json.loads(env.get("OFFICE_AI_FREE_CONNECTIONS","[]"))
  if not isinstance(entries,list) or len(entries)>100:raise ValueError()
  if not entries:return None,"connections_missing","Chưa có kết nối Free Only được cấu hình"
  allowed=[]
  confirmed=[]
  for x in entries:
   if not isinstance(x,dict):raise ValueError()
   expiry=x.get("approved_until")
   if x.get("free_confirmed") is True:
    confirmed.append(x)
    if type(expiry) is int and now<expiry<=now+31*86400:allowed.append(x)
  if not confirmed:return None,"free_approval_required","Chưa có kết nối được xác nhận Free Only"
  if not allowed:
   expired=all(type(x.get("approved_until")) is int and x["approved_until"]<=now for x in confirmed)
   return (None,"approval_expired","Phê duyệt Free Only đã hết hạn") if expired else (None,"approval_invalid","Phê duyệt Free Only cần thời hạn hợp lệ trong 31 ngày")
  clean=dict(env);clean["OFFICE_AI_FREE_CONNECTIONS"]=json.dumps(allowed)
  if not live_ai.catalog(clean,mode):return None,"credentials_missing","Kết nối đã duyệt chưa có thông tin xác thực hợp lệ trên máy chủ"
  return clean,"configured","Cấu hình Free Only hợp lệ; chưa kiểm tra kết nối nhà cung cấp"
 except (ValueError,TypeError,live_ai.Problem):raise Problem(503,"Cấu hình Free Only chưa hợp lệ") from None
def approved_env(env,owner,now,mode="task"):
 return configuration(env,owner,now,mode)[0]
def task_slot_allowed(s,env,role,revision,slot,now=None):
 return (s.get("task_allowed") is not False and (s["provider"]!="Cohere" or env.get("VERCEL_ENV")!="production" or s.get("task_allowed") is True)
         and task_model_allowed(s["provider"],s["model"],env,now,role=role,revision=revision,slot=slot))
def vault_public(row,env=None):
 # Explicit output projection; do not trust unexpected fields from upstream.
 out={"role":row["role"],"revision":row["revision"],"auto":row["auto"]}
 for name in ("primary","fallback"):
  s=row.get(name);out[name]=None if s is None else {k:s[k] for k in ("provider","model","connection","has_key","approved_until")}
  if s is not None and s.get("task_allowed") is False:out[name]["task_allowed"]=False
  if s is not None and env is not None and s["provider"]=="Cohere":
   out[name]["task_allowed"]=task_slot_allowed(s,env,row["role"],row["revision"],name)
 return out
def vault_enabled(env):
 return env.get("OFFICE_AI_VAULT_ENABLED")=="1"
def vault_context(owner,token,bridge,role,now,env=os.environ):
 if role not in live_ai.ROLES:raise Problem(400,"Nhân sự không hợp lệ")
 record=bridge("ai_vault_credentials",token_hash=token,role=role)
 if not isinstance(record,dict) or type(record.get("revision")) is not int or type(record.get("auto")) is not bool:raise Problem(503,"Kho API chưa sẵn sàng")
 supported=record.get("providers",list(LEGACY))
 if not isinstance(supported,list) or not all(isinstance(p,str) for p in supported):raise Problem(503,"Danh sách provider Cloud không hợp lệ")
 supported_test=record.get("testProviders",supported)
 if not isinstance(supported_test,list) or not all(isinstance(p,str) for p in supported_test) or not set(supported).issubset(supported_test):raise Problem(503,"Danh sách provider thử nghiệm Cloud không hợp lệ")
 active=set(enabled_providers(env)).intersection(supported)
 active_test=set(test_providers(env)).intersection(supported_test)
 entries=[];clean={"OFFICE_AI_ACCOUNT_ENABLED":"1","OFFICE_AI_ACCOUNT_OWNERS":owner,**{k:env[k] for k in (*POLICY_KEYS,"OFFICE_AI_TEST_QUOTA_ENABLED") if k in env}};route={"primary":None,"fallback":None,"auto":False}
 for name in ("primary","fallback"):
  s=record.get(name)
  if s is None:continue
  if not isinstance(s,dict) or s.get("connection")!="vault-"+role+"-"+name or not isinstance(s.get("api_key"),str):raise Problem(503,"Dữ liệu kho API không hợp lệ")
  route[name]={k:s[k] for k in ("provider","model","connection")}
  if s["provider"] not in active_test:continue
  key_env="OFFICE_AI_KEY_VAULT_"+name.upper()
  clean[key_env]=s["api_key"]
  entries.append({**{k:s.get(k) for k in ("provider","model","connection","approved_until")},"key_env":key_env,"free_confirmed":True,**({"cohere_role":role,"cohere_revision":record["revision"],"cohere_slot":name} if s["provider"]=="Cohere" else {}),**({"test_only":True} if s["provider"] not in active or not task_slot_allowed(s,env,role,record["revision"],name,now) else {})})
 route["auto"]=record["auto"] and route["fallback"] is not None
 clean["OFFICE_AI_FREE_CONNECTIONS"]=json.dumps(entries)
 return clean,route,record["revision"]
def account_status(owner,token,bridge,env,now):
 try:allowed,code,reason=configuration(env,owner,now)
 except Problem as error:
  if error.status!=503:raise
  return {"enabled":False,"configured":False,"freeOnly":True,"code":"configuration_invalid","reason":str(error)}
 result={"enabled":False,"configured":allowed is not None,"freeOnly":True,"code":code,"reason":reason}
 separate=env.get("OFFICE_AI_TEST_QUOTA_ENABLED")=="1"
 test_allowed=None
 if separate:
  try:test_allowed=approved_env(env,owner,now,"test")
  except Problem as error:
   if error.status!=503:raise
 if allowed is None and test_allowed is None:return result
 connections=sorted(live_ai.catalog(allowed)) if allowed is not None else []
 result["approvedConnectionCount"]=len(connections)
 result["approvedConnections"]=[dict(zip(("provider","model","connection"),slot)) for slot in connections]
 if separate:
  test_connections=sorted(live_ai.catalog(test_allowed,"test")) if test_allowed is not None else []
  result["approvedTestConnections"]=[dict(zip(("provider","model","connection"),slot)) for slot in test_connections]
  try:
   test=bridge("ai_test_status",token_hash=token)
   result["testEnabled"]=bool(test_connections) and isinstance(test,dict) and test.get("enabled") is True and test.get("countsTowardTaskQuota") is False
   result["testNoAppRateLimit"]=result["testEnabled"] and test.get("appRateLimited") is False
  except Exception as error:
   if getattr(error,"status",None) in (401,403):raise
   result["testEnabled"]=False
  result["testSeparate"]=True
 if allowed is None:
  return {**result,"configured":True,"code":"evaluation_only","reason":"Kết nối chỉ được duyệt kiểm tra bằng dữ liệu mẫu; không gửi nhiệm vụ thật."}
 try:
  quota=bridge("ai_quota_status",token_hash=token)
  if isinstance(quota,dict) and quota.get("appRateLimited") is False:
   if not {"ownCap","totalCap","nextAvailableAt"}.issubset(quota) or any(quota[k] is not None for k in ("ownCap","totalCap","nextAvailableAt")):raise ValueError()
   return {**result,"quota":{"appRateLimited":False,"ownCap":None,"totalCap":None},"remainingRequests":None,"taskNoAppRateLimit":True,"code":"ready","enabled":True,"reason":"Nhiệm vụ AI không giới hạn lượt từ website; hạn mức nhà cung cấp vẫn áp dụng; chưa xác minh kết nối nhà cung cấp"}
  if not isinstance(quota,dict) or any(type(quota.get(k)) is not int or quota[k]<0 for k in ("own","ownCap","total","totalCap","windowSeconds")) or min(quota["ownCap"],quota["totalCap"],quota["windowSeconds"])<=0 or quota["total"]<quota["own"]:raise ValueError()
  next_at=quota.get("nextAvailableAt")
  quota={k:quota[k] for k in ("own","ownCap","total","totalCap","windowSeconds")}
  if type(next_at) is int and now<next_at<=now+quota["windowSeconds"]:quota["nextAvailableAt"]=next_at
 except Exception as error:
  if getattr(error,"status",None) in (401,403):raise
  return {**result,"code":"quota_unavailable","reason":"Chưa xác minh được sổ hạn mức AI trên Cloud; chưa thể chạy AI"}
 # The D1 ledger conservatively reserves two attempts for each request.
 remaining=min(max(0,quota["ownCap"]-quota["own"]),max(0,quota["totalCap"]-quota["total"]))//2
 result.update({"quota":quota,"remainingRequests":remaining,"code":"ready" if remaining else "quota_exhausted","enabled":remaining>0,"reason":"Sẵn sàng gửi yêu cầu đã được người dùng cho phép; chưa xác minh kết nối nhà cung cấp" if remaining else "Đã hết hạn mức yêu cầu của ứng dụng; không gọi thêm API"})
 return result
def request_id(d):
 try:
  v=d.get("request_id")
  if not isinstance(v,str) or str(uuid.UUID(v))!=v:raise ValueError()
  return v
 except (ValueError,TypeError):raise Problem(400,"ID yêu cầu không hợp lệ") from None
def provider_pilot_scope(env):
 """Optional exact provider/model pair, supplied by the operator, not by the caller."""
 if "OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE" not in env:return None
 try:
  pair=json.loads(env["OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE"])
  if (not isinstance(pair,list) or len(pair)!=2 or not all(isinstance(x,str) for x in pair)
      or not valid_model(*pair)):raise ValueError()
  return tuple(pair)
 except (TypeError,ValueError):
  raise Problem(503,"Phạm vi thử hạn mức không hợp lệ") from None

def dispatch_account(d,token,bridge,env=os.environ,clock=time.time,adapter=live_ai.call_provider,*,workflow_id=None,runtime=False,background_model=False):
 owner=owner_for(bridge,token);action=d.get("action")
 if isinstance(action,str) and action.startswith("ai_account_harness_"):
  from harness_runtime import dispatch
  from scientific_runtime import EngineProblem
  try:return dispatch(d,owner,token,bridge,env,clock,adapter,sys.modules[__name__])
  except EngineProblem as e:raise Problem(e.status,str(e)) from None
 if action in ("ai_account_decision_status","ai_account_decision","ai_account_decision_poll","ai_account_decision_history","ai_account_decision_get","ai_account_decision_delete"):
  return decision_engine.dispatch(d,owner,token,bridge,env,clock,sys.modules[__name__])
 if action in ("ai_account_workflow_list","ai_account_workflow_create","ai_account_workflow_get","ai_account_workflow_preview","ai_account_workflow_step"):
  return workflow_account.dispatch(d,owner,token,bridge,env,clock,adapter,sys.modules[__name__])
 if action=="ai_account_vault_list":
  if not vault_enabled(env):return {"enabled":False,"roles":[]}
  result=bridge("ai_vault_list",token_hash=token)
  # Never return credential-bearing service responses to the browser.
  supported=result.get("providers",list(LEGACY))
  if not isinstance(supported,list) or not all(isinstance(p,str) for p in supported):raise Problem(503,"Danh sách provider Cloud không hợp lệ")
  supported_test=result.get("testProviders",supported)
  if not isinstance(supported_test,list) or not all(isinstance(p,str) for p in supported_test) or not set(supported).issubset(supported_test):raise Problem(503,"Danh sách provider thử nghiệm Cloud không hợp lệ")
  providers=[p for p in enabled_providers(env) if p in supported]
  tests=[p for p in test_providers(env) if p in supported_test]
  return {"enabled":True,"owner_id":owner,"providers":providers,"testProviders":tests,"roles":[vault_public(x,env) for x in result["roles"]]}
 if action=="ai_account_vault_save":
  if not vault_enabled(env):raise Problem(503,"Kho API chưa được bật")
  if d.get("expected_owner")!=owner:raise Problem(409,"Tài khoản đã thay đổi; tải lại trang")
  if d.get("role") not in live_ai.ROLES or type(d.get("revision")) is not int or type(d.get("auto")) is not bool or d.get("free_confirmed") is not True:raise Problem(400,"Cấu hình hoặc xác nhận chưa hợp lệ")
  slots={}
  for name in ("primary","fallback"):
   s=d.get(name)
   if s is None:slots[name]=None;continue
   if not isinstance(s,dict) or set(s)!={"provider","model","api_key"} or not all(isinstance(v,str) for v in s.values()):raise Problem(400,"Kết nối không hợp lệ")
   if not valid_model(s["provider"],s["model"]):raise Problem(400,"Provider hoặc model không hợp lệ")
   if s["provider"] not in test_providers(env):raise Problem(409,"Nhà cung cấp chưa được bật trên máy chủ")
   slots[name]={k:s[k] for k in ("provider","model","api_key")}
  r=bridge("ai_vault_save",token_hash=token,role=d["role"],revision=d["revision"],auto=d["auto"],free_confirmed=True,**slots)
  return {"saved":vault_public(r["saved"])}
 if action=="ai_account_status":
  now=int(clock())
  if vault_enabled(env):
   clean,route,revision=vault_context(owner,token,bridge,d.get("role","atlas"),now,env)
   return {**account_status(owner,token,bridge,clean,now),"vault":True,"savedRoute":route,"vaultOwner":owner,"vaultRevision":revision}
  return account_status(owner,token,bridge,env,now)
 # Read-only recovery stays available to the verified owner after AI approval expires.
 if action=="ai_account_get":
  return bridge("ai_quota_get",token_hash=token,request_id=request_id(d))
 if action=="ai_account_overview":
  return bridge("ai_task_overview",token_hash=token)
 if action=="ai_account_history":
  return bridge("ai_task_list",token_hash=token)
 if action=="ai_account_task":
  return bridge("ai_task_get",token_hash=token,request_id=request_id(d))
 if action=="ai_account_decide":
  digest=d.get("review_sha256");decision=d.get("decision")
  if not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest) or decision not in ("approved","rejected","revision_requested"):raise Problem(400,"Quyết định không hợp lệ")
  return bridge("ai_task_decide",token_hash=token,request_id=request_id(d),review_sha256=digest,decision=decision)
 if action!="ai_account_run":raise Problem(400,"Thao tác không hợp lệ")
 now=int(clock());vault_revision=None;allowed=None
 # Preserve authorization-before-payload validation for non-vault callers.
 incoming=d.get("payload")
 mode="test" if isinstance(incoming,dict) and incoming.get("mode")=="test" else "task"
 if not vault_enabled(env):
  allowed=approved_env(env,owner,now,mode)
  if allowed is None:raise Problem(503,"Chưa có cấu hình AI được duyệt")
 req=request_id(d);payload=d.get("payload")
 if not isinstance(payload,dict) or payload.get("role") not in live_ai.ROLES or payload.get("mode") not in ("test","task") or payload.get("free") is not True or payload.get("consent") is not True:raise Problem(400,"Cần cấu hình và xác nhận gửi dữ liệu")
 if payload["mode"]=="task" and (not isinstance(payload.get("task"),str) or not payload["task"].strip() or not 1<=len(payload["task"])<=6000):raise Problem(400,"Nhiệm vụ cần từ 1 đến 6000 ký tự")
 mode=payload["mode"]
 if vault_enabled(env):
  policy_env,route,vault_revision=vault_context(owner,token,bridge,payload["role"],now,env)
  if payload.get("vault_owner")!=owner or type(payload.get("vault_revision")) is not int or payload["vault_revision"]!=vault_revision:raise Problem(409,"Tài khoản hoặc phiên bản cấu hình đã thay đổi; tải lại")
  narrowed=d.get("single_attempt") is True and payload.get("auto") is False and payload.get("fallback") is None
  if payload.get("primary")!=route["primary"] or (not narrowed and (payload.get("auto") is not route["auto"] or (route["auto"] and payload.get("fallback")!=route["fallback"]))):
   raise Problem(409,"Cấu hình Agent đã thay đổi; tải lại trước khi gửi")
  allowed=approved_env(policy_env,owner,now,mode)
 if allowed is None:raise Problem(503,"Chưa có cấu hình AI được duyệt")
 persist=payload.get("save_history",False)
 if type(persist) is not bool or (persist and payload["mode"]!="task"):raise Problem(400,"Lưu lịch sử cần xác nhận riêng cho nhiệm vụ")
 try:
  primary=live_ai.validate_slot(payload.get("primary"))
  fallback=live_ai.validate_slot(payload.get("fallback")) if payload.get("auto") is True else None
  available=live_ai.catalog(allowed,mode)
 except live_ai.Problem as e:raise Problem(e.status,str(e)) from None
 if primary not in available:raise Problem(503,"Kết nối chính chưa được duyệt; không tự chuyển API")
 if mode=="task":
  from decision_model_router import load_profiles,rank
  from decision_intelligence import analyze
  slot_meta={"provider":primary[0],"model":primary[1],"connection":primary[2]}
  ranked=rank({"primary":slot_meta},payload["role"],analyze(payload["task"]),payload["task"],load_profiles(env,int(clock())))
  if ranked["recommended"] is None:raise Problem(409,"Model đã chọn không đáp ứng giới hạn context/token/quota đã xác minh")
 from decision_store import validate_task_link
 decision_link=validate_task_link(d,payload,owner,token,bridge,env,vault_revision,primary,sys.modules[__name__])
 fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
 lease=secrets.token_hex(32);args={"token_hash":token,"request_id":req,"fingerprint":fingerprint,"lease":lease}
 separate_test=payload["mode"]=="test" and env.get("OFFICE_AI_TEST_QUOTA_ENABLED")=="1"
 if separate_test and workflow_id is not None:raise Problem(400,"Không thể dùng kiểm tra kết nối trong quy trình")
 with span("quota_reserve"):
  reservation=bridge("ai_test_reserve",**args) if separate_test else bridge("ai_task_reserve",**args,**({"workflow_id":workflow_id} if workflow_id else {}),role=payload["role"],prompt=payload["task"]) if persist else bridge("ai_quota_reserve",**args)
 if reservation.get("granted") is not True:
  message="Kiểm tra quá nhanh; thử lại sau 60 giây. Không trừ quota nhiệm vụ." if reservation.get("status")=="test_rate_limited" else "Quota hết hoặc yêu cầu đã được ghi nhận; không gọi lại."
  return {"status":"paused","request_id":req,"message":message,"reservation":reservation.get("status")}
 if decision_link:
  try:
   linked=bridge("ai_decision_bind_task",**decision_link,task_request_id=req)
   if linked.get("bound") is not True:raise ValueError("unconfirmed binding")
  except Exception:
   log_failure("account_decision_bind_unconfirmed")
   recorded=False
   try:
    terminal=bridge("ai_task_finish" if persist else "ai_quota_finish",**args,status="paused")
    recorded=terminal.get("status")=="paused"
   except Exception:log_failure("account_decision_pause_unconfirmed")
   return {"status":"paused" if recorded else "review","request_id":req,"recorded":recorded,"message":"Chưa xác nhận liên kết quyết định; chưa gọi model. Kiểm tra trạng thái trước khi tiếp tục."}
 step_deadline=time.monotonic()+live_ai.STEP_PROVIDER_BUDGET_SECONDS if mode=="task" else None
 # Never replay an ambiguous upstream failure. Only an explicit 429 can fall back.
 def bounded(slot,key,role,task,mode):
  if runtime:
   gate=bridge("ai_workflow_runtime_gate",token_hash=token,workflow_id=workflow_id,request_id=req)
   if gate.get("allowed") is not True:raise live_ai.Problem(409,"Nhiệm vụ đã dừng; chưa gửi thêm yêu cầu")
  # Approval can expire while the request waits for its reservation or primary.
  # Recheck every attempt; a cached allowlist must not authorize an expired fallback.
  try:
   moment=int(clock());current_env=env
   if vault_revision is not None:
    current_env,_,revision=vault_context(owner,token,bridge,role,moment,env)
    if revision!=vault_revision:raise Problem(409,"Cấu hình Agent đã thay đổi")
   current=approved_env(current_env,owner,moment,mode)
   current_catalog=live_ai.catalog(current,mode) if current is not None else {}
  except (Problem,live_ai.Problem):raise live_ai.Problem(403,"Kết nối không còn được duyệt Free Only; không gửi thêm yêu cầu") from None
  if slot not in current_catalog or not secrets.compare_digest(key.encode(),current_catalog[slot].encode()):raise live_ai.Problem(403,"Kết nối không còn được duyệt Free Only; không gửi thêm yêu cầu")
  if mode=="task":
   from decision_model_router import load_profiles,rank
   from decision_intelligence import analyze
   selected={"provider":slot[0],"model":slot[1],"connection":slot[2]}
   if rank({"primary":selected},role,analyze(task),task,load_profiles(env,moment))["recommended"] is None:
    raise live_ai.Problem(409,"Kết nối không đáp ứng giới hạn đã xác minh; không tự chuyển provider")
  # Foreground probes, saved tasks and Harness model nodes share one atomic
  # provider budget. The optional pilot is vault-only so the Worker can verify
  # the exact current credential route; neither browser fields nor the model
  # choose policy limits. Flag-OFF behavior remains the existing ledger path.
  quota_on=env.get("OFFICE_AI_PROVIDER_QUOTA_ENABLED")=="1"
  model_lane=env.get("OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED")=="1"
  if quota_on or model_lane or background_model:
   try:pilot=provider_pilot_scope(env)
   except Problem:
    raise live_ai.Problem(409,"Phạm vi thử hạn mức không hợp lệ; chưa gửi yêu cầu",{"code":"provider_admission_held","http_status":None,"provider_dispatched":False}) from None
   if background_model and pilot is not None and slot[:2]!=pilot:
    raise live_ai.Problem(409,"Model ngoài phạm vi thử chạy nền; chưa gửi yêu cầu",{"code":"provider_admission_held","http_status":None,"provider_dispatched":False})
   use_admission=background_model or pilot is None or slot[:2]==pilot
  else:use_admission=False
  if use_admission:
   if not quota_on or vault_revision is None:
    raise live_ai.Problem(409,"Hạn mức provider cần kho API và chính sách đã duyệt; chưa gửi yêu cầu",{"code":"provider_admission_held","http_status":None,"provider_dispatched":False})
   from token_policy import harness_output_budget
   output,_=harness_output_budget(slot[0],slot[1],role,task,mode,runtime and d.get("harness_assisted") is True)
   system_bytes=len(live_ai.system_prompt(role).encode("utf-8")) if mode=="task" else 0
   # UTF-8 bytes plus unchanged output allowance and framing headroom form a
   # conservative admission envelope, not measured or billable token usage.
   reserved=len(task.encode("utf-8"))+system_bytes+output+256
   try:
    admission=bridge("ai_provider_reserve",**args,provider=slot[0],model=slot[1],
                     role=role,mode=mode,vault_revision=vault_revision,connection=slot[2],
                     reserved_tokens=reserved,system_prompt_utf8_bytes=system_bytes,max_output_tokens=output)
   except Exception:
    log_failure("account_admission_unconfirmed")
    raise live_ai.Problem(409,"Chưa xác nhận hạn mức provider; không gửi hoặc tự phát lại yêu cầu",{"code":"provider_admission_held","http_status":None,"provider_dispatched":False}) from None
   if not isinstance(admission,dict) or admission.get("granted") is not True:
    raise live_ai.Problem(409,"Hạn mức provider đã hết hoặc lần gọi đã được ghi nhận; không tự phát lại",{"code":"provider_admission_held","http_status":None,"provider_dispatched":False})
  def checkpoint(text):
   # Only user-opted saved tasks may write response text to Cloud.
   try:bridge("ai_task_checkpoint",**args,draft=text,provider=slot[0],model=slot[1])
   except Exception:
    # Final fenced write may still succeed; never retry inference.
    log_failure("account_partial_checkpoint_failed")
  try:
   with span("provider_adapter"):
    if adapter is live_ai.call_provider:
     return adapter(slot,key,role,task,mode,progress=checkpoint if persist and slot[0]=="Google Gemini" else None,step_deadline=step_deadline,assisted=runtime and d.get("harness_assisted") is True)
    return adapter(slot,key,role,task,mode)
  except live_ai.Problem as e:
   if e.status==503:raise live_ai.Problem(502,str(e) if e.diagnostic else "Nhà cung cấp tạm thời không khả dụng (HTTP 503); không gửi lại",e.diagnostic) from None
   raise
 try:
  result=live_ai.execute(payload,env=allowed,adapter=bounded)
  terminal=result.get("status","review")
  if terminal=="failed" and any(x.get("code") in (502,504) for x in result.get("attempts",[])):terminal="review"
  if terminal not in ("completed","paused","failed","review"):terminal="review"
  # This line contains only transport metadata and request ID; no prompts, keys,
  # model content, raw provider response or reasoning. Existing quota remains.
  diagnostics=[x["diagnostic"] for x in result.get("attempts",[]) if isinstance(x.get("diagnostic"),dict)]
  if isinstance(result.get("diagnostic"),dict) and result["diagnostic"] not in diagnostics:diagnostics.append(result["diagnostic"])
  if diagnostics:print("office_ai_diagnostic "+json.dumps({"request_id":req,"status":terminal,"attempts":diagnostics},ensure_ascii=True,separators=(",",":")),flush=True)
 except Exception:
  log_failure("account_provider_outcome_unknown")
  result={"status":"review","message":"Không xác định được kết quả; không tự gửi lại"};terminal="review"
 try:
  with span("provider_ledger"):
   if persist:
    saved={"draft":result.get("text"),"provider":result.get("provider"),"model":result.get("model")} if terminal=="completed" else {}
    if terminal=="review" and result.get("partial_text") and result.get("provider") and result.get("model"):
     saved={"draft":result["partial_text"],"provider":result["provider"],"model":result["model"]}
    finished=bridge("ai_task_finish",**args,status=terminal,**saved)
   else:finished=bridge("ai_test_finish" if separate_test else "ai_quota_finish",**args,status=terminal)
  if not isinstance(finished,dict) or finished.get("status")!=terminal:raise RuntimeError("Unconfirmed ledger finish")
 except Exception:
  log_failure("account_ledger_unconfirmed")
  return {"status":"review","request_id":req,"recorded":False,"message":"Chưa xác nhận ghi nhận kết quả. Có thể kiểm tra trạng thái hoặc chủ động gửi yêu cầu mới.",**({"diagnostic":result["diagnostic"]} if isinstance(result.get("diagnostic"),dict) else {}),**({"partial_text":result["partial_text"]} if isinstance(result.get("partial_text"),str) else {})}
 return {**result,"status":terminal,"request_id":req,"recorded":True}
