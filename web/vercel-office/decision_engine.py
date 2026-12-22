"""Advisory workflow selection; Modal Jeeves is the sole paid decision adapter.
No provider switching, execution, memory, or publication is authorized here.
"""
import time
from decision_questions import PROTOCOL
import decision_intelligence
import atlas_cloud
import modal_decision
import modal_async
# Owner-directed operational hold. Re-enable only in a reviewed release.
MODAL_MAINTENANCE = True
PRESETS={
 "quick":("atlas","mia","emma"),
 "standard":("atlas","sofia","mia","eva","emma"),
 "research":("atlas","sofia","oliver","kai","mia","eva","emma"),
 "science":("atlas","sofia","leo","noah","oliver","kai","mia","eva","emma","hugo","iris"),
 "journalism":("atlas","sofia","oliver","kai","mia","eva","emma","hugo","iris"),
 "data":("atlas","leo","noah","mia","eva","emma","hugo")}
CRITERIA={"quick":"Simple writing or rewriting with little research","standard":"General editorial task","research":"Literature search or research synthesis","science":"Scientific paper or experiment planning","journalism":"News reporting and fact checking","data":"Data analysis or statistics"}
def local_choice(goal):
 kind=decision_intelligence.analyze(goal)["primary"]
 return {"science":"science","journalism":"journalism","data":"data","research":"research","verification":"research","editing":"quick","translation":"quick"}.get(kind,"standard")
def recommendation(choice,source,confidence=None):
 return {"status":"ready","source":source,"preset":choice,"roles":list(PRESETS[choice]),"confidence":confidence,"advisory":True}
def _dispatch(d,owner,token,bridge,env,clock,account):
 Problem=account.Problem
 if d["action"]=="ai_account_decision_status":
  now=int(clock())
  commission=modal_decision.commissioning_id(env,owner,now)
  modal_status="maintenance" if MODAL_MAINTENANCE and not commission else modal_decision.readiness(env,owner,token,bridge,now)
  clef_status=atlas_cloud.readiness(env,owner,token,bridge,now)
  return {"jevEnabled":False,"clefEnabled":clef_status=="ready","clefStatus":clef_status,"modalConfigured":modal_decision.configured(env),"modalEnabled":modal_status=="ready","modalStatus":modal_status,"localEnabled":True,"reasoningConfigured":account.vault_enabled(env),"paid":True,"model":modal_decision.MODEL}
 if d.get("protocol")==PROTOCOL and d.get("engine") in ("clef","modal") and env.get("OFFICE_DECISION_SEMANTIC_ENABLED")!="1":raise Problem(503,"Phân tích model có cấu trúc chưa được bật")
 if d.get("protocol") not in (None,PROTOCOL):raise Problem(400,"Phiên bản Decision Engine không được hỗ trợ")
 if d.get("expected_owner")!=owner:raise Problem(409,"Tài khoản đã thay đổi")
 goal=d.get("goal")
 if not isinstance(goal,str) or not goal.strip() or len(goal.encode("utf-16-le"))//2>1500:raise Problem(400,"Mục tiêu cần từ 1 đến 1500 ký tự")
 if d.get("engine")=="auto":
  analysis=decision_intelligence.analyze(goal)
  # Local warning is an escalation veto, not a reason to send the goal to AI.
  if analysis["injectionWarning"]:
   return {**recommendation(local_choice(goal),"local"),"routing_hint":"local","automaticSelection":"local_review_required","message":"Mục tiêu có chỉ dẫn liên quan quyền hệ thống; chỉ rà soát nội bộ, không gửi model."}
  if analysis.get("clearLocalRule") and analysis["confidence"]>=decision_intelligence.threshold(env):
   return {**recommendation(local_choice(goal),"local"),"routing_hint":"local","automaticSelection":"clear_local_rule"}
  if env.get("OFFICE_DECISION_SEMANTIC_ENABLED")=="1" and d.get("clef_consent") is True and d.get("free") is True and atlas_cloud.available(env,owner,token,bridge,int(clock())):
   return {**atlas_cloud.decide(d,goal,owner,token,bridge,env,clock,account,PRESETS),"automaticSelection":"consented_clef"}
  return {**recommendation(local_choice(goal),"local"),"routing_hint":"clef","automaticSelection":"needs_cloud_consent","message":"Quy tắc nội bộ chưa đủ chắc chắn; xác nhận gửi Clef hoặc rà soát kế hoạch thủ công."}
 if d.get("engine")=="local":
  choice=local_choice(goal)
  return {**recommendation(choice,"local"),"routing_hint":"local" if choice=="quick" else "clef"}
 if d.get("engine")=="reasoning":
  from decision_reasoning import decide
  return decide(d,owner,token,bridge,env,clock,account)
 if d.get("engine")=="modal":return modal_decision.decide(d,goal,owner,token,bridge,env,clock,account,PRESETS,CRITERIA)
 if d.get("engine")=="clef":return atlas_cloud.decide(d,goal,owner,token,bridge,env,clock,account,PRESETS)
 raise Problem(400,"Decision Engine không hợp lệ")


def dispatch(d,owner,token,bridge,env,clock,account):
 started=time.perf_counter()
 if d.get("action") in ("ai_account_decision_history","ai_account_decision_get","ai_account_decision_delete"):
  if env.get("OFFICE_DECISIONS_ENABLED")!="1":raise account.Problem(503,"Lưu quyết định chưa bật")
  action={"ai_account_decision_history":"ai_decision_list","ai_account_decision_get":"ai_decision_get","ai_account_decision_delete":"ai_decision_delete"}[d["action"]]
  args={"token_hash":token}
  if action!="ai_decision_list":args["request_id"]=account.request_id(d)
  if action=="ai_decision_delete" and d.get("expected_owner")!=owner:raise account.Problem(409,"Tài khoản đã thay đổi")
  result=bridge(action,**args)
  if action=="ai_decision_get" and (result.get("decision") or {}).get("workflow_id"):
   from decision_lifecycle import workflow_state
   workflow=bridge("ai_workflow_get",token_hash=token,workflow_id=result["decision"]["workflow_id"])
   result["decision"]["execution"]=workflow_state(workflow.get("workflow"))
  elif action=="ai_decision_get" and ((result.get("decision") or {}).get("result") or {}).get("audit",{}).get("taskRequestId"):
   from decision_lifecycle import workflow_state
   task_id=result["decision"]["result"]["audit"]["taskRequestId"]
   ledger=bridge("ai_quota_get",token_hash=token,request_id=task_id)
   result["decision"]["execution"]=workflow_state({"stages":[{"status":ledger.get("status"),"has_draft":ledger.get("status")=="completed"}]})
  return result
 if d.get("action")=="ai_account_decision_status":
  result=_dispatch(d,owner,token,bridge,env,clock,account)
  store_enabled=False
  if env.get("OFFICE_DECISIONS_ENABLED")=="1":
   try:
    probe=bridge("ai_decision_list",token_hash=token)
    store_enabled=isinstance(probe.get("decisions"),list)
   except Exception as error:
    if getattr(error,"status",None) in (401,403):raise
  return {**result,"intelligenceVersion":decision_intelligence.VERSION,"protocol":PROTOCOL,"semanticEnabled":env.get("OFFICE_DECISION_SEMANTIC_ENABLED")=="1","storeEnabled":store_enabled,"modalPending":modal_async.pending(d.get("_modal_ticket",""),env,owner,int(clock()))}
 if d.get("action")=="ai_account_decision_poll":
  if d.get("expected_owner")!=owner:raise account.Problem(409,"Tài khoản đã thay đổi")
  goal=d.get("goal")
  if not isinstance(goal,str) or not goal.strip() or len(goal.encode("utf-16-le"))//2>1500:raise account.Problem(400,"Nhập lại mục tiêu ban đầu")
  goal=goal.strip()
  result,ctx,created=modal_async.poll(d,goal,owner,token,bridge,env,clock,account,PRESETS,maintenance=MODAL_MAINTENANCE)
  if result.get("status")=="pending":return result
  # Elapsed time includes the previous invocations, not just this result read.
  return _project_result(result,ctx,goal,owner,token,bridge,env,clock,account,time.perf_counter()-max(0,int(clock())-created))
 # Validate before any history lookup or reservation.
 if d.get("expected_owner")!=owner:raise account.Problem(409,"Tài khoản đã thay đổi")
 goal=d.get("goal")
 if not isinstance(goal,str) or not goal.strip() or len(goal.encode("utf-16-le"))//2>1500:raise account.Problem(400,"Mục tiêu cần từ 1 đến 1500 ký tự")
 goal=goal.strip();d={**d,"goal":goal}
 if d.get("protocol") not in (None,PROTOCOL):raise account.Problem(400,"Phiên bản phân tích không được hỗ trợ")
 if d.get("engine") not in ("auto","local","clef","modal","reasoning"):raise account.Problem(400,"Decision Engine không hợp lệ")
 if d["engine"]=="modal" and MODAL_MAINTENANCE:
  commission=modal_decision.commissioning_id(env,owner,int(clock()))
  if not commission or goal!=modal_decision.COMMISSION_GOAL or d.get("protocol")!=PROTOCOL or d.get("save_decision") is True:
   raise account.Problem(503,"Modal Jeeves đang bảo trì; chỉ cho phép mẫu kiểm thử được duyệt.")
  # Pin every attempt and client to one durable reservation, never a new ID.
  d={**d,"request_id":commission,"save_decision":False,"allow_cache":False}
 from decision_store import store_context
 if d["engine"]=="clef" and (d.get("clef_consent") is not True or d.get("free") is not True):raise account.Problem(400,"Cần xác nhận dữ liệu và Free Only cho Clef")
 if d["engine"]=="modal" and (d.get("modal_consent") is not True or d.get("free") is True):raise account.Problem(400,"Cần xác nhận riêng chi phí Modal")
 if d["engine"]=="modal" and modal_async.pending(d.get("_modal_ticket",""),env,owner,int(clock())):
  raise account.Problem(409,"Đã có lượt Jeeves đang chờ; chỉ lấy kết quả.")
 if d.get("modal_async") is True and (d["engine"]!="modal" or d.get("protocol")!=PROTOCOL or env.get("OFFICE_DECISION_SEMANTIC_ENABLED")!="1"):
  raise account.Problem(400,"Chế độ Jeeves bất đồng bộ không hợp lệ")
 if d["engine"]=="reasoning" and (d.get("reasoning_consent") is not True or d.get("free") is not True):raise account.Problem(400,"Cần xác nhận phân tích sâu Free Only")
 ctx=store_context(d,owner,token,bridge,env,clock,account)
 if ctx and ctx["reservation"].get("granted") is not True:
  return {"status":"review","source":d["engine"],"advisory":True,"message":"ID quyết định đã ghi nhận; đọc lịch sử, không tự gửi lại.","decision":ctx["reservation"].get("decision")}
 if ctx and ctx.get("cached"):
  details=ctx["cached"]["result"]
  # Only local results are reused; reproject current quota and routing each time.
  result={"status":"ready","source":"local","advisory":True,"roles":details["intent"]["roles"],"confidence":details["confidence"]["score"]}
  result=decision_intelligence.enrich(result,goal,owner,token,bridge,env,clock,account,started)
  result["intelligence"]["metrics"]["cache"]="scoped_local_hit_revalidated"
 else:
  try:
   result=modal_async.start(d,goal,ctx,owner,token,bridge,env,clock,account,PRESETS,CRITERIA) if d.get("modal_async") is True else _dispatch(d,owner,token,bridge,env,clock,account)
  except Exception:
   if ctx:
    failed={"protocol":PROTOCOL,"version":decision_intelligence.VERSION,"decisionId":ctx["args"]["fingerprint"],"needsReview":True,"warnings":["Phân tích bị từ chối hoặc chưa xác minh được; không tự gọi lại."],"lifecycle":{"state":"failed","authority":"advisory_only"},"audit":{"source":d["engine"],"status":"failed","timestamp":int(clock())}}
    try:bridge("ai_decision_finish",**ctx["args"],state="failed",result=failed)
    except Exception:pass
   raise
  if result.get("status")=="pending":return result
  return _project_result(result,ctx,goal,owner,token,bridge,env,clock,account,started)
 return _finish_projection(ctx,result,bridge)


def _project_result(result,ctx,goal,owner,token,bridge,env,clock,account,started):
 if ctx:result["_project"]=ctx["args"]["project_id"]
 result=decision_intelligence.enrich(result,goal,owner,token,bridge,env,clock,account,started)
 return _finish_projection(ctx,result,bridge)


def _finish_projection(ctx,result,bridge):
 from decision_store import finish
 result.pop("_project",None)
 if ctx:
  try:result=finish(ctx,result,bridge)
  except Exception:
   details=result["intelligence"];details["needsReview"]=True;details["warnings"].append("Chưa xác minh được lưu quyết định; kiểm tra lịch sử, không tự gọi lại model.");details["lifecycle"]["state"]="warning"
   result={**result,"status":"review","decisionRecorded":False,"message":"Chưa xác minh được lưu quyết định; đọc trạng thái, không tự gọi lại model."}
 return result
