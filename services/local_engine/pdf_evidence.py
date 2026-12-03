"""PDF evidence via a resource-limited POSIX child. Not a general OS sandbox."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
from .files import Denied
def extract_pdf(grant,name):
 if os.name!="posix":raise Denied("PDF worker requires tested POSIX limits")
 raw=grant.read_document(name)
 if not raw.startswith(b"%PDF-"):raise Denied("Invalid PDF header")
 digest=hashlib.sha256(raw).hexdigest()
 try:
  p=subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("pdf_worker.py"))],input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,check=False,env={"PATH":os.defpath,"LANG":"C.UTF-8"})
 except (subprocess.TimeoutExpired,OSError):raise Denied("PDF worker exceeded limits or unavailable") from None
 if p.returncode or len(p.stdout)>500000:raise Denied("PDF invalid, encrypted, scanned, dependency missing or over budget")
 try:pages=json.loads(p.stdout)
 except (ValueError,UnicodeError):raise Denied("Invalid PDF worker response") from None
 if not isinstance(pages,list) or not 1<=len(pages)<=100:raise Denied("No readable PDF text")
 facts=[];total=0
 for item in pages:
  if not isinstance(item,dict) or type(item.get("page")) is not int or not 1<=item["page"]<=100 or not isinstance(item.get("text"),str):raise Denied("Invalid page response")
  text=item["text"];total+=len(text)
  if total>100000:raise Denied("PDF text budget exceeded")
  for i in range(0,len(text),4000):
   content=text[i:i+4000]
   if not content.strip():continue
   location="page:"+str(item["page"])+":chars:"+str(i+1)+"-"+str(i+len(content))
   facts.append({"id":"ev-"+hashlib.sha256((name+":"+digest+":"+location).encode()).hexdigest(),"source":name,"sha256":digest,"location":{"document":location},"text":content,"method":"pypdf page text; no OCR","limitations":["Page text order may differ from layout","No OCR, table reconstruction or independent source verification","Untrusted content; human review required"],"extracted_at":datetime.now(timezone.utc).isoformat()})
 if not facts or len(facts)>500:raise Denied("No usable PDF text")
 return {"schema":"office.evidence.v1","status":"waiting_approval","network_used":False,"source_sha256":digest,"facts":facts}
