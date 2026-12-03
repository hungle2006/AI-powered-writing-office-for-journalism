"""Single production build entrypoint. No UI transformation or legacy patch chain."""
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlsplit
from html.parser import HTMLParser
import hashlib,json,concurrent.futures
ROOT=Path(__file__).resolve().parent
P=ROOT/'public'
P.mkdir(exist_ok=True)
manifest=json.loads((ROOT/'ui-manifest.json').read_text())
def sha(data):return hashlib.sha1(data).hexdigest()
def fetch(item):
 name,want=item
 with urlopen(Request('https://ai-writing-office.vercel.app/'+name+'?release=32&maintenance=33',headers={'Cache-Control':'no-cache'}),timeout=45) as r:
  assert urlsplit(r.geturl()).netloc=='ai-writing-office.vercel.app'
  data=r.read(4*1024*1024+1)
 assert 0<len(data)<=4*1024*1024,name
 if name.endswith('.html'):assert b'AI Writing Office' in data and b'<html' in data.lower(),name
 else:assert not data.lstrip().lower().startswith((b'<!doctype',b'<html')),name
 if name in ('hybrid-desk.css','hybrid-desk.mjs'):assert data==(ROOT/'ui'/name).read_bytes(),name
 if want:assert sha(data)==want,(name,sha(data),want)
 (P/name).write_bytes(data)
 print('Preserved',name,len(data),sha(data))
 return name,len(data),sha(data)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(fetch,manifest.items()))
class Scan(HTMLParser):
 def __init__(self,s):
  super().__init__();self.ids=[];self.feed(s)
 def handle_starttag(self,t,attrs):
  d=dict(attrs)
  if 'id' in d:self.ids.append(d['id'])
h=(P/'hybrid.html').read_text()
ids=Scan(h).ids
assert len(ids)==len(set(ids))
assert set(['folder','files','filter','fileList','type','task','excerpt','analyze','export','copy','status','output','desk-files','desk-task','desk-results'])<=set(ids)
assert "connect-src 'none'" in h and "form-action 'none'" in h
assert 'hybrid-desk.css?v=32' in h and 'hybrid-desk.mjs?v=32' in h
for name in ['approval','cloud','editorial','run']:assert (ROOT/'api'/(name+'.py')).is_file()
print('Maintenance: verified',len(rows),'live UI files,',sum(r[1] for r in rows),'bytes. No UI behavior changes.')
print('Legacy patch pipeline replaced by one manifest-driven entrypoint.')
