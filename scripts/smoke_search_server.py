"""Exercise a real local container and gateway response contract; no external tunnel."""
import http.client
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"web/vercel-office"))
import search_gateway as gateway

def request(path,payload=None,token=True):
    conn=http.client.HTTPConnection("127.0.0.1",8765,timeout=5)
    headers={"Content-Type":"application/json"}
    if token:headers["Authorization"]="Bearer "+os.environ["OFFICE_SEARCH_TOKEN"]
    try:
        conn.request("POST" if payload is not None else "GET",path,json.dumps(payload) if payload is not None else None,headers)
        r=conn.getresponse()
        return r.status,json.loads(r.read(256001))
    finally:conn.close()

def main():
    for attempt in range(20):
        try:
            status,value=request("/v1/status")
            if status==200:break
        except (OSError,ValueError):
            pass
        time.sleep(1)
    else:raise RuntimeError("Container did not become healthy")
    assert value["pages"]==1
    assert request("/v1/status",token=False)[0]==401
    owner="11111111-1111-1111-1111-111111111111"
    env={"OFFICE_SEARCH_ENABLED":"1","OFFICE_SEARCH_OWNERS":owner,
         "OFFICE_SEARCH_URL":"https://search.example.org","OFFICE_SEARCH_TOKEN":os.environ["OFFICE_SEARCH_TOKEN"],
         "OFFICE_SEARCH_ACCESS_ID":"x"*32,"OFFICE_SEARCH_ACCESS_SECRET":"y"*64}
    # Fixture session and local transport; real service retrieval, NOT a live Vercel/TLS test.
    def transport(url,headers,path,payload):
        assert headers["Authorization"]=="Bearer "+os.environ["OFFICE_SEARCH_TOKEN"]
        status,value=request(path,payload)
        assert status==200
        return value
    r=gateway.dispatch({"action":"search_research","expected_owner":owner,"consent":True,
                        "query":"example domain","limit":1},"fixture-session",None,
                       lambda *_:owner,env,transport)
    assert len(r["packet"]["sources"])==1
    assert r["packet"]["sources"][0]["url"]=="https://example.org/"
    assert r["packet"]["sources"][0]["verification"]=="retrieved_not_fact_verified"
    print(json.dumps({"pages":value["pages"],"sources":1,"authenticated_local_http":True,
                      "gateway_contract":True,"remote_tls_verified":False,"ai_calls":0}))

if __name__=="__main__":main()
