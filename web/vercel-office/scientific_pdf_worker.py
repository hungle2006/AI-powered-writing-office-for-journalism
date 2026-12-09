"""Standalone parser; stdin bytes only. No path or URL input."""
import resource,sys,io,json
def limit(which,n):
 soft,hard=resource.getrlimit(which)
 if hard!=resource.RLIM_INFINITY:n=min(n,hard)
 resource.setrlimit(which,(n,n))
def main():
 limit(resource.RLIMIT_AS,384*1024*1024)
 limit(resource.RLIMIT_CPU,8)
 limit(resource.RLIMIT_CORE,0)
 from pypdf import PdfReader
 raw=sys.stdin.buffer.read(8_000_001)
 if len(raw)>8_000_000:raise ValueError()
 reader=PdfReader(io.BytesIO(raw),strict=True)
 if reader.is_encrypted or not 1<=len(reader.pages)<=100:raise ValueError()
 pages=[];total=0
 for i,page in enumerate(reader.pages,1):
  text=page.extract_text() or ""
  total+=len(text)
  if total>100000:raise ValueError()
  if text.strip():pages.append({"page":i,"text":text})
 if not pages:raise ValueError()
 sys.stdout.write(json.dumps(pages,ensure_ascii=True))
if __name__=="__main__":
 try:main()
 except Exception:sys.exit(2)
