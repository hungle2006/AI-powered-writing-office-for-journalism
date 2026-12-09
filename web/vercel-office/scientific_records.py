"""Bounded server-generated scientific records in the existing versioned project.

Only authenticated gateway code may write records. Never treat them as verified
claims; a record is a historical result at an exact source revision.
"""
import hashlib,json,uuid
from datetime import datetime,timezone
from scientific_runtime import require,EngineProblem

MAX_RECORDS=8
MAX_BYTES=64000
ALLOWED={"search","citation","evidence","knowledge","statistics","review"}

def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()
def existing(project):
    rows=project.get("scientific_records",[])
    require(isinstance(rows,list) and len(rows)<=MAX_RECORDS and all(isinstance(r,dict) and isinstance(r.get("record_id"),str) for r in rows),"Invalid scientific record store")
    require(len(encoded(rows))<=MAX_BYTES,"Scientific record storage limit")
    return rows
def preserve(project,payload):
    if "scientific_records" in project:payload["scientific_records"]=existing(project)
    return payload
def before_run(project,request):
    require(type(request.get("retain",False)) is bool,"Invalid retention consent")
    if not request.get("retain"):return
    require(request.get("operation") in ALLOWED and isinstance(request.get("parameters",{}),dict) and "pdf_base64" not in request.get("parameters",{}),"Only bounded nonbinary results may be saved")
    if len(existing(project))>=MAX_RECORDS:raise EngineProblem(409,"Scientific record store full; delete a selected record first")
def append(project,request,result):
    rows=existing(project)
    record={"record_id":str(uuid.uuid4()),"created_at":datetime.now(timezone.utc).isoformat(),
            "project_revision":project["revision"],"operation":result["operation"],"input_sha256":digest([request["operation"],request.get("parameters",{})]),
            "result_sha256":digest(result),"result":result,"verification":"historical_candidate"}
    new=[*rows,record]
    if len(new)>MAX_RECORDS or len(encoded(new))>MAX_BYTES:raise EngineProblem(413,"Scientific record budget exceeded; result not retained")
    return new,record
def payload(project,rows):
    return {**{k:project[k] for k in ("topic","kind","draft","sources","notes","checks","status") if k in project},"scientific_records":rows}
def remove(project,record_id):
    rows=existing(project)
    require(isinstance(record_id,str),"Invalid record ID")
    out=[r for r in rows if r["record_id"]!=record_id]
    if len(out)==len(rows):raise EngineProblem(404,"Scientific record not found")
    return out
