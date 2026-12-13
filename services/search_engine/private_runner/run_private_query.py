"""Private runner only; bounded search metadata, no document download."""
import hashlib
import json
import os
import re
import time
from urllib.request import build_opener,ProxyHandler,HTTPRedirectHandler,Request
from urllib.error import URLError
from urllib.parse import urlencode,urlsplit

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None

def main():
    q=os.environ["OFFICE_PUBLIC_QUERY"]
    if not 1<=len(q)<=180 or q!=q.strip() or any(ord(c)<32 or ord(c)==127 for c in q):raise SystemExit("Invalid query")
    opener=build_opener(ProxyHandler({}),NoRedirect())
    base="http://127.0.0.1:8888"
    for _ in range(20):
        try:
            with opener.open(base+"/",timeout=2) as res:
                if res.status==200:break
        except (URLError,OSError):pass
        time.sleep(1)
    else:raise SystemExit("Search unavailable")
    try:
        with opener.open(Request(base+"/search?"+urlencode({"q":q,"format":"json","safesearch":1}),headers={"Accept":"application/json"}),timeout=20) as res:
            raw=res.read(512001)
        if len(raw)>512000:raise ValueError()
        rows=json.loads(raw)["results"]
        if not isinstance(rows,list):raise ValueError()
        out=[]
        for row in rows[:30]:
            if not isinstance(row,dict):continue
            u,n=row.get("url"),row.get("title")
            if not isinstance(u,str) or len(u)>2048 or re.search(r"[\x00-\x20\\\x7f]",u) or not isinstance(n,str) or not n.strip():continue
            # Match only arXiv Atom article identifiers; never follow an HTTP URL.
            if re.fullmatch(r"http://arxiv\.org/abs/(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Za-z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?",u):
                u="https"+u[4:]
            p=urlsplit(u)
            if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443):continue
            out.append({"url":p._replace(fragment="").geturl(),"title":" ".join(n.split())[:300]})
            if len(out)>=5:break
        with open("result.json","x",encoding="utf-8") as f:json.dump({"schema":"office.private-runner-discovery.v1","query_sha256":hashlib.sha256(q.encode()).hexdigest(),"results":out},f,ensure_ascii=False)
    except Exception:raise SystemExit("Search result unavailable") from None

if __name__=="__main__":main()
