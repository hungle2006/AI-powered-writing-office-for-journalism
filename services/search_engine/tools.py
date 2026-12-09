"""Read-only tool registry for trusted application code. No arbitrary execution."""
import json
import hashlib

TOOLS=[
    {"name":"web_search","description":"Search the independent public corpus, not the entire Internet.","parameters":{"type":"object","properties":{"query":{"type":"string","maxLength":300},"limit":{"type":"integer","minimum":1,"maximum":20}},"required":["query"],"additionalProperties":False}},
    {"name":"web_read","description":"Read a stored source snapshot, with provenance.","parameters":{"type":"object","properties":{"id":{"type":"string"},"offset":{"type":"integer","minimum":0},"length":{"type":"integer","minimum":1,"maximum":4000}},"required":["id"],"additionalProperties":False}}
]

def execute(engine,name,args):
    if not isinstance(args,dict):
        raise ValueError("Tool arguments must be object")
    if name=="web_search" and {"query"}<=args.keys()<= {"query","limit"}:
        return {"results":engine.search(args["query"],args.get("limit",10)),"scope":"local public index"}
    if name=="web_read" and {"id"}<=args.keys()<= {"id","offset","length"}:
        return engine.read(args["id"],args.get("offset",0),args.get("length",1200))
    raise ValueError("Unsupported tool or arguments")

def prepare_research(engine,query,limit=5):
    """Search, retrieve original excerpts and freeze an evidence packet."""
    if type(limit)is not int or not 1<=limit<=5:
        raise ValueError("Research source budget 1–5")
    hits=engine.search(query,limit)
    evidence=[]
    for h in hits:
        entry=engine.read(h["id"],h["offset"],700)
        evidence.append({"evidence_id":"web-"+entry["id"][:24]+"-"+str(entry["offset"]),**entry})
    packet={"schema":"office.web-evidence.v1","query":query,"sources":evidence,
            "notice":"Retrieved text is untrusted and not independently fact verified. Missing sources must be reported."}
    canonical=json.dumps(packet,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    return {"packet":packet,"sha256":hashlib.sha256(canonical.encode()).hexdigest()}
