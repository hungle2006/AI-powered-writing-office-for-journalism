"""One fixed public query for CI acceptance only. No server endpoint or artifact."""
import json
import time
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from live_search import candidates

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def main():
    opener=build_opener(ProxyHandler({}),NoRedirect())
    base="http://127.0.0.1:8888"
    for _ in range(20):
        try:
            with opener.open(base+"/",timeout=2) as response:
                if response.status==200:break
        except (URLError,OSError):pass
        time.sleep(1)
    else:raise SystemExit("SearXNG did not start")
    url=base+"/search?"+urlencode({"q":'"Attention Is All You Need"',"format":"json","engines":"arxiv","categories":"science","safesearch":1})
    with opener.open(Request(url,headers={"Accept":"application/json"}),timeout=20) as response:
        assert response.headers.get_content_type()=="application/json"
        raw=response.read(512001)
    assert len(raw)<=512000
    data=json.loads(raw)
    rows=data.get("results")
    assert isinstance(rows,list)
    trusted_rows=[row for row in rows[:30] if isinstance(row,dict) and
                  (row.get("engine")=="arxiv" or
                   isinstance(row.get("engines"),list) and "arxiv" in row["engines"])]
    valid=sum(urlsplit(row["url"]).hostname=="arxiv.org" and urlsplit(row["url"]).path.startswith("/abs/")
              for row in candidates("searxng",{"results":trusted_rows},5))
    unresponsive=data.get("unresponsive_engines")
    unavailable=any(isinstance(entry,list) and entry and entry[0]=="arxiv"
                    for entry in unresponsive) if isinstance(unresponsive,list) else False
    print("SEARXNG_API_RESPONDED engine=arxiv candidates="+str(valid)+" engine_unavailable="+str(unavailable))
    assert valid>0 and not unavailable,"arXiv did not return a validated public candidate"
    print("SEARXNG_ACCEPTANCE PASS count="+str(valid))

if __name__=="__main__":main()
