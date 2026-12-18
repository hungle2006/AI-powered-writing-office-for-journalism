"""Shared Office Intelligence, private opt-in Clef bridge. The existing Google session is authoritative.
No browser credential, arbitrary endpoint, external fallback, paid activation or automatic retry.
"""
import hashlib,hmac,json,math,re
from urllib.request import Request,build_opener
from urllib.error import HTTPError
from live_ai import NoRedirect
from decision_questions import PROTOCOL,validate as validate_analysis
OWNER_EMAIL="hungle06.01.01@gmail.com"
MODEL="@cf/cloudflare/clef-flash"
USER_AGENT="AI-Writing-Office/0.21.3 (+https://ai-writing-office.vercel.app/)"
ENDPOINT=re.compile(r"https://office-ai-cloud\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.workers\.dev/v1/decide")
HEX=re.compile(r"[0-9a-f]{64}")
def approval_expiry(env,owner):
 if env.get("VERCEL_ENV")!="production" or env.get("OFFICE_INTELLIGENCE_ENABLED")!="1" or env.get("OFFICE_INTELLIGENCE_FREE_CONFIRMED")!="1" or env.get("OFFICE_INTELLIGENCE_OWNER_ID")!=owner:return None
 expiry=env.get("OFFICE_INTELLIGENCE_APPROVED_UNTIL","")
 return int(expiry) if isinstance(expiry,str) and re.fullmatch(r"[0-9]{1,12}",expiry) else None
def configuration(env,owner,now):
 expiry=approval_expiry(env,owner)
 if expiry is None or not now<expiry<=now+31*86400:return None
 endpoint,key=(env.get(k,"") for k in ("OFFICE_INTELLIGENCE_ENDPOINT","OFFICE_INTELLIGENCE_SIGNING_KEY"))
 if not all(isinstance(s,str) for s in (endpoint,key)) or not ENDPOINT.fullmatch(endpoint) or not HEX.fullmatch(key):return None
 return endpoint,key
def verified_owner(bridge,token,owner):
 result=bridge("status",token_hash=token)
 user=result.get("user") if isinstance(result,dict) else None
 return isinstance(user,dict) and user.get("id")==owner and user.get("email")==OWNER_EMAIL
def available(env,owner,token,bridge,now):
 return configuration(env,owner,now) is not None and verified_owner(bridge,token,owner)
def readiness(env,owner,token,bridge,now):
 expiry=approval_expiry(env,owner)
 if expiry is not None and 0<expiry<=now and verified_owner(bridge,token,owner):return "approval_expired"
 return "ready" if available(env,owner,token,bridge,now) else "unavailable"
def transport(endpoint,key,owner,request_id,goal,now,presets,protocol=None):
 body=json.dumps({"owner_id":owner,"request_id":request_id,"consent":True,"goal":goal,**({"protocol":PROTOCOL} if protocol==PROTOCOL else {})},ensure_ascii=False,separators=(",",":")).encode("utf-8")
 stamp=str(now)
 sig=hmac.new(bytes.fromhex(key),b"atlas.v1\nPOST\n/v1/decide\n"+stamp.encode()+b"\n"+body,hashlib.sha256).hexdigest()
 req=Request(endpoint,data=body,headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":USER_AGENT,"X-Atlas-Timestamp":stamp,"X-Atlas-Signature":sig},method="POST")
 with build_opener(NoRedirect()).open(req,timeout=8) as response:
  raw=response.read(16385)
  if len(raw)>16384:raise ValueError("oversize")
  data=json.loads(raw)
 if not isinstance(data,dict) or data.get("request_id")!=request_id or data.get("recorded") is not True or data.get("source")!="clef" or data.get("advisory") is not True:raise ValueError("unverified response")
 if protocol==PROTOCOL:
  analysis=validate_analysis({"answers":data.get("analysis",{}).get("answers"),"model":data.get("analysis",{}).get("modelRevision"),"usage":data.get("analysis",{}).get("usage",{})})
  if data.get("status") not in ("ready","review"):raise ValueError("invalid status")
  return {"status":data["status"],"source":"clef","advisory":True,"analysis":analysis,"confidence":analysis["answers"]["intent"]["confidence"],"request_id":request_id,"recorded":True,"usage":analysis["usage"],"providerCalls":data.get("providerCalls") if type(data.get("providerCalls")) is int and 0<=data["providerCalls"]<=1 else None}
 if data.get("status")=="review":return {"status":"review","source":"clef","advisory":True,"message":"Clef chưa xác minh được quyết định; hãy chọn nhân sự thủ công.","request_id":request_id,"recorded":True}
 choice,confidence=data.get("preset"),data.get("confidence")
 if data.get("status")!="ready" or not isinstance(choice,str) or choice not in presets or type(confidence) not in (int,float) or not math.isfinite(confidence) or not .75<=confidence<=1:raise ValueError("invalid decision")
 return {"status":"ready","source":"clef","advisory":True,"preset":choice,"roles":list(presets[choice]),"confidence":confidence,"request_id":request_id,"recorded":True}
def decide(d,goal,owner,token,bridge,env,clock,account,presets):
 if d.get("clef_consent") is not True or d.get("free") is not True:raise account.Problem(400,"Cần xác nhận gửi mục tiêu đến Office Intelligence Cloud trong chế độ Free Only")
 config=configuration(env,owner,int(clock()))
 if config is None or not verified_owner(bridge,token,owner):raise account.Problem(403,"Office Intelligence Cloud chưa được cấp quyền Free Only cho tài khoản này")
 if len(goal.encode("utf-8"))>4500:raise account.Problem(400,"Mục tiêu quá dài")
 req=account.request_id(d)
 # Second has its own provider-quota hold and duplicate ledger. Never reserve ordinary agent quota here.
 # Recheck the session and time immediately before the only outbound request.
 if configuration(env,owner,int(clock()))!=config or not verified_owner(bridge,token,owner):raise account.Problem(403,"Quyền Office Intelligence Cloud đã thay đổi")
 try:return transport(*config,owner,req,goal,int(clock()),presets,**({"protocol":PROTOCOL} if d.get("protocol")==PROTOCOL else {}))
 except HTTPError as e:
  status=e.code;e.close()
  if status==429:return {"status":"review","source":"clef","advisory":True,"request_id":req,"message":"Office Intelligence Cloud bị giới hạn (HTTP 429). Nếu đã hết Neurons Free, hạn mức làm mới lúc 07:00 giờ Việt Nam. Không tự gửi lại."}
  return {"status":"review","source":"clef","advisory":True,"request_id":req,"message":"Office Intelligence Cloud trả HTTP "+str(status)+"; không tự gửi lại."}
 except Exception:return {"status":"review","source":"clef","advisory":True,"request_id":req,"message":"Chưa xác minh được phản hồi Office Intelligence Cloud; không tự gửi lại."}
