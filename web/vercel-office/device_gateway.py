"""Device protocol: short-lived one-time pairing, scoped token, no source transfer."""
import hashlib,os,re,secrets,uuid
class Problem(Exception):
 def __init__(self,status,message):super().__init__(message);self.status=status
OWNER_ACTIONS=frozenset(("device_begin","device_list","device_revoke"))
DEVICE_ACTIONS=frozenset(("device_redeem","device_heartbeat","device_disconnect"))
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def credential(value):
 if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",value):raise Problem(400,"Mã không hợp lệ")
 return digest(value)
def dispatch_device(d,session,bridge,env=os.environ):
 action=d.get("action")
 if env.get("OFFICE_DEVICE_ENABLED")!="1":raise Problem(503,"Hybrid Device chưa được kích hoạt")
 if action in OWNER_ACTIONS:
  if not session:raise Problem(401,"Cần đăng nhập Cloud")
  if action=="device_begin":
   label=d.get("label")
   if not isinstance(label,str) or not 1<=len(label.strip())<=60 or any(ord(c)<32 for c in label):raise Problem(400,"Tên thiết bị không hợp lệ")
   code=secrets.token_urlsafe(32)
   result=bridge(action,token_hash=session,id=str(uuid.uuid4()),label=label.strip(),code_hash=digest(code))
   return {**result,"pair_code":code}
  if action=="device_list":return bridge(action,token_hash=session)
  try:device_id=str(uuid.UUID(d.get("id","")))
  except (ValueError,TypeError,AttributeError):raise Problem(400,"ID không hợp lệ") from None
  return bridge(action,token_hash=session,id=device_id)
 if action=="device_redeem":
  code_hash=credential(d.get("pair_code"))
  token=secrets.token_urlsafe(32)
  result=bridge(action,code_hash=code_hash,token_hash=digest(token))
  return {**result,"device_token":token}
 if action in ("device_heartbeat","device_disconnect"):
  device_hash=credential(d.get("device_token"))
  if action=="device_disconnect":return bridge(action,device_token_hash=device_hash)
  activity=d.get("activity")
  if activity not in ("idle","busy","paused"):raise Problem(400,"Trạng thái không hợp lệ")
  return bridge(action,device_token_hash=device_hash,activity=activity)
 raise Problem(400,"Thao tác không hợp lệ")
