import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from services.search_engine.engine import Engine
from services.search_engine.api import make_server

class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/"index.db"
        e=Engine(self.db)
        e.enqueue("https://example.org/")
        def fetch(url):
            if url.endswith("robots.txt"):return 404,"text/plain",b""
            return 200,"text/html",b"<title>Office search</title><p>Independent research evidence.</p>"
        e.crawl(1,0,transport=fetch,sleep=lambda _:None)
        e.close()
        self.token="a"*64
        self.server=make_server(self.db,self.token,0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)
        self.tmp.cleanup()
    def request(self,path,value=None,token=True,origin=False):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        headers={}
        if token:headers["Authorization"]="Bearer "+self.token
        if origin:headers["Origin"]="https://other.org"
        try:
            if value is None:conn.request("GET",path,headers=headers)
            else:
                headers["Content-Type"]="application/json"
                conn.request("POST",path,json.dumps(value),headers=headers)
            r=conn.getresponse()
            return r.status,json.loads(r.read())
        finally:conn.close()
    def test_auth_and_read_only(self):
        self.assertEqual(self.request("/v1/status",token=False)[0],401)
        self.assertEqual(self.request("/v1/status",origin=True)[0],403)
        self.assertEqual(self.request("/v1/status")[1]["pages"],1)
        status,body=self.request("/v1/tools/execute",{"name":"web_search","args":{"query":"research"}})
        self.assertEqual(status,200)
        self.assertEqual(len(body["results"]),1)
        self.assertEqual(self.request("/v1/tools/execute",{"name":"crawl","args":{}})[0],400)
        status,body=self.request("/v1/research",{"query":"research"})
        self.assertEqual(status,200)
        self.assertEqual(len(body["packet"]["sources"]),1)
