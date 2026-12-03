"""Local 12-role editorial DAG. External roles remain paused until authorized integration exists."""
import json,re
from .queue import Queue,ROLES
from .files import Denied
def plan(pack,kind,topic):
 if kind not in ("journalism","academic") or not isinstance(topic,str) or not 1<=len(topic.strip())<=180:raise Denied("Invalid workflow")
 if not isinstance(pack,dict) or pack.get("schema")!="office.evidence.v1" or pack.get("network_used") is not False or pack.get("status")!="waiting_approval":raise Denied("Invalid pack")
 facts=pack.get("facts");digest=pack.get("source_sha256")
 if not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest) or not isinstance(facts,list) or not 1<=len(facts)<=500:raise Denied("Invalid pack")
 ids=[]
 for f in facts:
  if not isinstance(f,dict) or not isinstance(f.get("id"),str) or not re.fullmatch("ev-[a-f0-9]{64}",f["id"]) or f.get("sha256")!=digest:raise Denied("Invalid provenance")
  ids.append(f["id"])
 if len(set(ids))!=len(ids):raise Denied("Duplicate evidence")
 roles=[
 ("01-atlas","atlas","code",[]),("02-leo","leo","code",["01-atlas"]),("03-oliver","oliver","code",["02-leo"]),
 ("04-sofia","sofia","external",["03-oliver"]),("05-noah","noah","external",["03-oliver"]),
 ("06-kai","kai","external",["04-sofia"]),("07-eva","eva","external",["05-noah","06-kai"]),
 ("08-mia","mia","external",["07-eva"]),("09-emma","emma","external",["08-mia"]),
 ("10-luna","luna","code",["09-emma"]),("11-hugo","hugo","code",["10-luna"]),("12-iris","iris","code",["11-hugo"])]
 assert {x[1] for x in roles}==ROLES
 # Store only the declared identifiers and topic; no raw excerpts or provider keys.
 return [{"id":i,"role":r,"kind":k,"deps":deps,"input":{"kind":kind,"topic":topic,"ids":ids,"source_sha256":digest} if i.startswith("01") else {}} for i,r,k,deps in roles]
def start(queue,owner,key,pack,kind,topic):
 job=queue.submit(owner,key,plan(pack,kind,topic))
 for _ in range(12):
  task=queue.claim(owner,job)
  if task is None:break
  role=task["role"]
  if role not in ("atlas","leo","oliver"):
   queue.save(owner,job,task["id"],task["lease"],{"reason":"Authorized draft required"},status="paused")
   break
  if role=="atlas":
   result={"kind":task["input"]["kind"],"topic":task["input"]["topic"],"evidence_count":len(task["input"]["ids"]),"method":"local plan"}
  elif role=="leo":result={"evidence_count":len(pack["facts"]),"source_sha256":pack["source_sha256"],"method":"declared provenance structure check; not independent verification"}
  else:result={"evidence_ids":[f["id"] for f in pack["facts"]],"method":"local evidence index; no fabricated citations"}
  queue.save(owner,job,task["id"],task["lease"],result,status="completed")
 snapshot=queue.snapshot(owner,job)
 return {"schema":"office.workflow.status.v1","id":snapshot["id"],"status":snapshot["status"],"network_used":False,"tasks":[{k:t[k] for k in ("id","role","kind","status","attempts")} for t in snapshot["tasks"]]}
