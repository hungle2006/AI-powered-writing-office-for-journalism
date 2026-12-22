"""Bounded Modal continuation; a single POST, read-only result retrieval.

The pending locator and existing D1 reservation lease are kept in an authenticated,
encrypted, same-origin HttpOnly cookie by the gateway. No raw goal or provider
credentials are stored in that cookie, and no new GPU job is created by polling.
"""
import base64,hashlib,hmac,json,re,secrets,uuid
from urllib.error import HTTPError
from urllib.request import Request,build_opener
from live_ai import NoRedirect
from decision_questions import PROTOCOL
import modal_decision as modal

COOKIE="office_modal_receipt_v1"
TTL=900
MAX_POLLS=4
MAX_TICKET=3600
AAD=b"office.modal.result-receipt.v1"
NAMESPACE="office.modal.jeeves.v1"

def _key(env):
    # Domain-separated derivation from the existing private provider credentials;
    # rotation invalidates old receipts. Never put those credentials in a ticket.
    secret=env.get("OFFICE_MODAL_SECRET","")
    key=env.get("OFFICE_MODAL_KEY","")
    if not modal.configured(env):raise ValueError("Modal receipt key unavailable")
    return hmac.new(secret.encode(),AAD+b"\0"+key.encode(),hashlib.sha256).digest()

def _seal(data,env):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw=json.dumps(data,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()
    nonce=secrets.token_bytes(12)
    encoded=base64.urlsafe_b64encode(nonce+AESGCM(_key(env)).encrypt(nonce,raw,AAD)).decode().rstrip("=")
    if len(encoded)>MAX_TICKET:raise ValueError("Modal receipt too large")
    return encoded

def _open(ticket,env,owner,now):
    if not isinstance(ticket,str) or not 1<=len(ticket)<=MAX_TICKET or not re.fullmatch(r"[A-Za-z0-9_-]+",ticket):
        raise ValueError("Modal receipt unavailable")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw=base64.b64decode(ticket+"="*(-len(ticket)%4),altchars=b"-_",validate=True)
    data=json.loads(AESGCM(_key(env)).decrypt(raw[:12],raw[12:],AAD))
    # Receipts are generated only by this server, still validate bounded shape.
    if (not isinstance(data,dict) or data.get("owner")!=owner or
        type(data.get("expires")) is not int or not now<data["expires"]<=now+TTL or
        type(data.get("polls")) is not int or not 0<=data["polls"]<MAX_POLLS or
        not isinstance(data.get("request_id"),str) or str(uuid.UUID(data["request_id"]))!=data["request_id"] or
        not re.fullmatch(r"[a-f0-9]{64}",data.get("fingerprint","")) or
        not re.fullmatch(r"[a-f0-9]{64}",data.get("lease","")) or
        not re.fullmatch(r"[a-f0-9]{64}",data.get("goal_hash","")) or
        type(data.get("started")) is not int or not 0<=now-data["started"]<TTL):
        raise ValueError("Modal receipt invalid or expired")
    data["location"]=modal.result_locator(data["location"])
    return data

def pending(ticket,env,owner,now):
    try:_open(ticket,env,owner,now);return True
    except Exception:return False

def _fingerprint(owner,goal):
    return hashlib.sha256(json.dumps([NAMESPACE,owner,modal.MODEL,goal],ensure_ascii=True).encode()).hexdigest()

def _goal_hash(goal):
    return hashlib.sha256(goal.encode("utf-8")).hexdigest()

def _args(state,token):
    return {"token_hash":token,"request_id":state["request_id"],"fingerprint":state["fingerprint"],"lease":state["lease"]}

def _review(message):
    return {"status":"review","source":"modal","advisory":True,"message":message}

def _finish(state,token,bridge,result,provider_calls=1):
    terminal="completed" if result.get("status")=="ready" else "review"
    try:
        if bridge("ai_quota_finish",**_args(state,token),status=terminal).get("status")!=terminal:raise ValueError()
    except Exception:
        return {**_review("Chưa xác minh được ledger; không tự gửi lại."),"_modal_ticket":""}
    return {**result,"request_id":state["request_id"],"recorded":True,"providerCalls":provider_calls,"_modal_ticket":""}

def _pending(state,location,env):
    state={**state,"location":modal.result_locator(location)}
    return {"status":"pending","source":"modal","advisory":True,"request_id":state["request_id"],
            "providerCalls":1,"message":"Jeeves đang xử lý; chỉ lấy kết quả của lượt đã gửi.",
            "_modal_ticket":_seal(state,env)}

def _request_result(request,state,env,presets,token,bridge):
    opener=build_opener(NoRedirect())
    try:
        try:
            with opener.open(request,timeout=modal.POST_WAIT) as response:
                raw=response.read(32769)
        except HTTPError as error:
            if error.code!=303:
                code=error.code;error.close()
                return _finish(state,token,bridge,_review("Jeeves Modal trả HTTP "+str(code)+"; không tự gửi lại."))
            try:location=modal.result_locator(error.headers.get("Location"))
            finally:error.close()
            if state["polls"]>=MAX_POLLS:
                return _finish(state,token,bridge,_review("Đã đạt giới hạn lấy kết quả; không gửi lại GPU."))
            return _pending(state,location,env)
        return _finish(state,token,bridge,modal.decode_response(raw,presets,PROTOCOL))
    except Exception:
        # No retry of uncertain POST. A transport failure never creates a new GPU call.
        return _finish(state,token,bridge,_review("Chưa xác minh được phản hồi Jeeves; không tự gửi lại."))

def start(d,goal,ctx,owner,token,bridge,env,clock,account,presets,criteria):
    now=int(clock())
    if d.get("modal_consent") is not True or d.get("free") is True or d.get("protocol")!=PROTOCOL:
        raise account.Problem(400,"Cần xác nhận riêng GPU và giao thức phân tích.")
    if len(goal.encode("utf-8"))>4500:raise account.Problem(400,"Mục tiêu quá dài")
    cfg=modal.configuration(env,owner,now)
    if not cfg or not modal.verified_owner(bridge,token,owner):
        raise account.Problem(403,"Jeeves chưa được cấp quyền")
    # Fail before reservation if encryption is unavailable.
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    AESGCM(_key(env))
    req=account.request_id(d)
    state={"owner":owner,"request_id":req,"fingerprint":_fingerprint(owner,goal),
           "goal_hash":_goal_hash(goal),"lease":secrets.token_hex(32),"started":now,
           "expires":min(now+TTL,int(env["OFFICE_MODAL_APPROVED_UNTIL"])),"polls":0}
    if ctx:
        # Explicit history consent only; never store the session token.
        state["store"]={k:v for k,v in ctx["args"].items() if k!="token_hash"}
    if bridge("ai_quota_reserve",**_args(state,token)).get("granted") is not True:
        return _review("Yêu cầu đã ghi nhận hoặc không đủ quota; không tự gửi lại.")
    try:
        current=modal.configuration(env,owner,int(clock()))
        allowed=bool(current and all(hmac.compare_digest(a,b) for a,b in zip(cfg,current)) and modal.verified_owner(bridge,token,owner))
    except Exception:allowed=False
    if not allowed:
        return _finish(state,token,bridge,_review("Quyền GPU đã thay đổi; không gửi lại."),provider_calls=0)
    return _request_result(modal.modal_request(goal,cfg,presets,criteria,PROTOCOL),state,env,presets,token,bridge)

def poll(d,goal,owner,token,bridge,env,clock,account,presets,*,maintenance):
    now=int(clock())
    cfg=modal.configuration(env,owner,now)
    if not cfg or not modal.verified_owner(bridge,token,owner):
        raise account.Problem(403,"Quyền lấy kết quả Jeeves không còn hiệu lực.")
    try:state=_open(d.get("_modal_ticket",""),env,owner,now)
    except Exception:raise account.Problem(409,"Không mở được biên nhận Jeeves hoặc đã hết hạn.") from None
    if maintenance and (modal.commissioning_id(env,owner,now)!=state["request_id"] or goal!=modal.COMMISSION_GOAL):
        raise account.Problem(503,"Jeeves chỉ cho phép biên nhận kiểm thử được duyệt.")
    if not hmac.compare_digest(state["goal_hash"],_goal_hash(goal)):
        raise account.Problem(409,"Nhập lại chính xác mục tiêu đã gửi để lấy kết quả, không gửi GPU mới.")
    if bridge("ai_quota_get",token_hash=token,request_id=state["request_id"]).get("status")!="reserved":
        return {**_review("Lượt đã kết thúc hoặc không còn biên nhận; không gửi lại."),"_modal_ticket":""},None,state["started"]
    state["polls"]+=1
    request=Request(state["location"],headers={"Modal-Key":cfg[0],"Modal-Secret":cfg[1],"Accept":"application/json"},method="GET")
    result=_request_result(request,state,env,presets,token,bridge)
    ctx={"args":{**state["store"],"token_hash":token}} if "store" in state else None
    return result,ctx,state["started"]
