import hashlib
import unittest
from unittest.mock import Mock
import search_gateway as g

OWNER="11111111-1111-1111-1111-111111111111"
ENV={"OFFICE_SEARCH_ENABLED":"1","OFFICE_SEARCH_OWNERS":OWNER,"OFFICE_SEARCH_URL":"https://search.example.org",
     "OFFICE_SEARCH_TOKEN":"a"*64,"OFFICE_SEARCH_ACCESS_ID":"b"*32,"OFFICE_SEARCH_ACCESS_SECRET":"c"*64}
def auth(bridge,session):return OWNER

class GatewayTests(unittest.TestCase):
    def request(self,action,**kwargs):
        return {"action":action,"expected_owner":OWNER,"consent":True,**kwargs}
    def test_disabled_and_owner(self):
        transport=Mock()
        self.assertEqual(g.dispatch({"action":"search_status"},"session",None,auth,{},transport),{"enabled":False})
        with self.assertRaises(g.Problem):
            g.dispatch({"action":"search_status"},"session",None,auth,{**ENV,"OFFICE_SEARCH_OWNERS":""},transport)
        transport.assert_not_called()
    def test_no_crawl_or_unapproved_query(self):
        transport=Mock()
        for data in (self.request("crawl"),self.request("search_query",query="abc",consent=False),
                     self.request("search_query",query="abc",project="private"),self.request("search_query",query="abc",expected_owner="wrong")):
            with self.assertRaises(g.Problem):g.dispatch(data,"session",None,auth,ENV,transport)
        transport.assert_not_called()
    def test_status_and_public_query_only(self):
        t=Mock(return_value={"pages":1,"frontier":{"done":1},"scope":"public corpus"})
        self.assertTrue(g.dispatch({"action":"search_status"},"session",None,auth,ENV,t)["enabled"])
        t.return_value={"results":[],"scope":"local public index"}
        data=g.dispatch(self.request("search_query",query="giáo dục"),"session",None,auth,ENV,t)
        self.assertEqual(data["results"],[])
        url,headers,path,payload=t.call_args.args
        self.assertEqual(url,ENV["OFFICE_SEARCH_URL"])
        self.assertEqual(path,"/v1/tools/execute")
        self.assertEqual(payload,{"name":"web_search","args":{"query":"giáo dục","limit":5}})
        self.assertNotIn(OWNER,str(payload));self.assertNotIn("session",str(payload))
    def test_malformed_response_and_digest(self):
        p={"schema":"office.web-evidence.v1","query":"abc","sources":[],"notice":"not verified"}
        t=Mock(return_value={"packet":p,"sha256":"a"*64})
        with self.assertRaises(g.Problem):g.dispatch(self.request("search_research",query="abc"),"session",None,auth,ENV,t)
        t.return_value={"packet":p,"sha256":hashlib.sha256(g.encoded(p)).hexdigest()}
        self.assertEqual(g.dispatch(self.request("search_research",query="abc"),"session",None,auth,ENV,t)["packet"],p)
    def test_worker_mode_is_opt_in_and_keeps_dedicated_credentials(self):
        env={**ENV, "OFFICE_SEARCH_TRANSPORT":"workers-dev",
             "OFFICE_SEARCH_URL":"https://ai-writing-office-native-search.account.workers.dev"}
        url,headers=g.configuration(env)
        self.assertEqual(url,env["OFFICE_SEARCH_URL"])
        self.assertEqual(headers,{"Authorization":"Bearer "+ENV["OFFICE_SEARCH_TOKEN"],"Accept":"application/json",
                                  "User-Agent":"AI-Writing-Office-Native-Search/1.0"})
        for override in ({"OFFICE_SEARCH_URL":"https://another-worker.account.workers.dev"},
                         {"OFFICE_SEARCH_URL":env["OFFICE_SEARCH_URL"]+".example.org"},
                         {"OFFICE_SEARCH_TRANSPORT":"unsupported"},
                         {"OFFICE_SEARCH_TOKEN":"short"}):
            with self.assertRaises(g.Problem):g.configuration({**env,**override})

    def test_fixed_https_origin(self):
        for url in ("http://search.example.org","https://search.example.org/path","https://user@search.example.org","https://127.0.0.1","https://search.example.org:8443","https://search.internal"):
            with self.assertRaises(g.Problem):g.configuration({**ENV,"OFFICE_SEARCH_URL":url})


class RealTLSTransportTests(unittest.TestCase):
    """Locally trusted TLS exercise of actual urllib transport; no cloud credentials."""
    def test_tls_certificate_and_no_redirect(self):
        import http.server
        import json
        import shutil
        import ssl
        import subprocess
        import tempfile
        import threading
        from pathlib import Path
        from unittest.mock import patch
        if not shutil.which("openssl"):
            self.skipTest("openssl is required for local TLS fixture")
        requests=[]
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                requests.append((self.path,self.headers.get("Authorization"),
                                 self.headers.get("CF-Access-Client-Id"),
                                 self.headers.get("CF-Access-Client-Secret"),
                                 json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                if self.path=="/redirect":
                    self.send_response(307)
                    self.send_header("Location","/should-not-follow")
                    self.end_headers()
                    return
                body=b'{"results":[],"scope":"local public index"}'
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        with tempfile.TemporaryDirectory() as work:
            cert=Path(work)/"cert.pem";key=Path(work)/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                "-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost","-keyout",str(key),"-out",str(cert)],
                check=True,capture_output=True)
            server=http.server.HTTPServer(("127.0.0.1",0),Handler)
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                url="https://localhost:"+str(server.server_port)
                _,headers=g.configuration(ENV)
                payload={"name":"web_search","args":{"query":"public evidence","limit":5}}
                # The untrusted self-signed certificate must fail under normal trust.
                with self.assertRaises(g.Problem):g.upstream(url,headers,"/v1/tools/execute",payload)
                self.assertEqual(requests,[])
                trust=ssl.create_default_context(cafile=str(cert))
                with patch.object(ssl,"_create_default_https_context",return_value=trust):
                    result=g.upstream(url,headers,"/v1/tools/execute",payload)
                    self.assertEqual(result["results"],[])
                    with self.assertRaises(g.Problem):g.upstream(url,headers,"/redirect",payload)
                    with self.assertRaises(g.Problem):g.upstream(url.replace("localhost","127.0.0.1"),headers,"/v1/tools/execute",payload)
                self.assertEqual([r[0] for r in requests],["/v1/tools/execute","/redirect"])
                self.assertEqual(requests[0][1:],(headers["Authorization"],headers["CF-Access-Client-Id"],headers["CF-Access-Client-Secret"],payload))
            finally:
                server.shutdown();server.server_close();thread.join(5)
