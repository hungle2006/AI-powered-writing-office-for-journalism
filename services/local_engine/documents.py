"""Bounded OOXML evidence, no archive extraction or formula execution."""
import io, zipfile, hashlib, re
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET
from datetime import datetime, timezone
from .files import Denied
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_XML=2_000_000
def check_archive(z):
 entries=z.infolist()
 if len(entries)>256 or sum(x.file_size for x in entries)>8_000_000:raise Denied("Archive budget exceeded")
 names=set()
 for x in entries:
  n=x.filename
  if n in names or n.startswith("/") or "\\" in n or ".." in n.split("/") or x.flag_bits&1 or x.file_size>MAX_XML or x.file_size>max(1,x.compress_size)*200:raise Denied("Unsafe archive member")
  if n.lower().endswith((".bin",".exe",".dll")) or "externallinks/" in n.lower():raise Denied("Active or external content rejected")
  names.add(n)
 return names
def xml(z,name):
 try:
  with z.open(name) as f: raw=f.read(MAX_XML+1)
  if len(raw)>MAX_XML:raise Denied("XML budget exceeded")
  text=raw.decode("utf-8-sig")
  if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)",text,re.I):raise Denied("DTD/entity prohibited")
  if re.search(r"<\?xml[^?]*encoding\s*=\s*['\"](?!utf-8['\"])",text,re.I):raise Denied("XML encoding prohibited")
  return ET.fromstring(text)
 except (KeyError,UnicodeError,ET.ParseError,zipfile.BadZipFile):raise Denied("Invalid or missing XML") from None
def extract(grant,name):
 if PurePosixPath(name).suffix.lower()=='.pdf':
  from .pdf_evidence import extract_pdf
  return extract_pdf(grant,name)
 raw=grant.read_document(name);sha=hashlib.sha256(raw).hexdigest();facts=[];chars=0
 def add(location,value):
  nonlocal chars
  if not value.strip():return
  if len(value)>4000 or len(facts)>=500 or chars+len(value)>100000:raise Denied("Evidence text budget exceeded")
  chars+=len(value)
  facts.append({"id":"ev-"+hashlib.sha256((name+":"+sha+":"+location).encode()).hexdigest(),"source":name,"sha256":sha,"location":{"document":location},"text":value,"method":"OOXML explicit text/scalar extraction","limitations":["Untrusted content; human review required","No formula evaluation or external requests"],"extracted_at":datetime.now(timezone.utc).isoformat()})
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   check_archive(z)
   ext=PurePosixPath(name).suffix.lower()
   if ext==".docx":
    for i,p in enumerate(xml(z,"word/document.xml").iter(W+"p"),1):
     add("paragraph:"+str(i),"".join(t.text or "" for t in p.iter(W+"t")))
   elif ext==".xlsx":
    shared=[]
    if "xl/sharedStrings.xml" in z.namelist():
     for si in xml(z,"xl/sharedStrings.xml").iter(S+"si"):
      shared.append("".join(t.text or "" for t in si.iter(S+"t")))
      if len(shared)>10000:raise Denied("Shared string budget exceeded")
    sheets=sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml",n))
    if not sheets or len(sheets)>20:raise Denied("Sheet budget exceeded")
    for sheet in sheets:
     seen=set()
     for c in xml(z,sheet).iter(S+"c"):
      ref=c.get("r","")
      if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}",ref) or ref in seen:raise Denied("Invalid cell reference")
      seen.add(ref)
      if len(seen)>10000:raise Denied("Cell budget exceeded")
      if c.find(S+"f") is not None:continue
      v=c.findtext(S+"v","");typ=c.get("t","")
      if typ=="s":
       if not re.fullmatch(r"[0-9]{1,6}",v) or int(v)>=len(shared):raise Denied("Invalid shared string")
       v=shared[int(v)]
      elif typ=="inlineStr":v="".join(t.text or "" for t in c.iter(S+"t"))
      elif typ in ("e","b"):continue
      add(sheet+":"+ref,v)
   else:raise Denied("Unsupported document")
 except (zipfile.BadZipFile,OSError):raise Denied("Invalid OOXML archive") from None
 return {"schema":"office.evidence.v1","status":"waiting_approval","network_used":False,"source_sha256":sha,"facts":facts}
