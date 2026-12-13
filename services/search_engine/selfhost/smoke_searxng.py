"""One fixed public query for CI acceptance only. No server endpoint or artifact."""
import json
import time
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.error import URLError
from urllib.parse import urlencode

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
    url=base+"/search?"+urlencode({"q":"wind energy","format":"json","engines":"wikipedia","safesearch":1})
    with opener.open(Request(url,headers={"Accept":"application/json"}),timeout=20) as response:
        assert response.headers.get_content_type()=="application/json"
        raw=response.read(512001)
    assert len(raw)<=512000
    data=json.loads(raw)
    rows=data.get("results")
    assert isinstance(rows,list)
    valid=sum(isinstance(row,dict) and isinstance(row.get("url"),str) and row["url"].startswith("https://") for row in rows)
    assert valid>0,"No HTTPS results from the configured test engine"
    print("SEARXNG_ACCEPTANCE PASS count="+str(valid))

if __name__=="__main__":main()
