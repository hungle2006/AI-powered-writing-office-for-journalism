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
    def test_bounded_text_control_and_unicode_parity(self):
        for value in [None,True,0,[],{},'',*[chr(i) for i in range(256)],'Việt 😀','\ud800','\udfff','\ue000','\uffff']:
            expected=isinstance(value,str) and 0<len(value)<=5 and not any(ord(c)<32 and c not in "\n\t" or 0xd800<=ord(c)<=0xdfff for c in value)
            self.assertEqual(g.bounded_text(value,5),expected)
        self.assertFalse(g.bounded_text("abcdef",5))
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

    def test_ncbi_explicit_destination_and_lease_before_any_fetch(self):
        from unittest.mock import patch
        from ncbi_pmc_oai import FLAG
        env={**ENV,"OFFICE_LIVE_SEARCH_ENABLED":"1"}
        target="pmc-ncbi:PMC9992853"
        request=self.request("search_live_read",target=target)
        bridge=Mock()
        with patch("ncbi_pmc_oai.fetch_record") as fetch,patch("ncbi_pmc_oai.extract_record") as extract:
            for data,settings,status in (
                (request,env,503),({**request,"consent":False},{**env,FLAG:"1"},409),
                ({**request,"expected_owner":"wrong"},{**env,FLAG:"1"},409),
                ({**request,"target":"pmc-ncbi:PMC0"},{**env,FLAG:"1"},400),
            ):
                with self.subTest(status=status),self.assertRaises(g.Problem) as err:
                    g.dispatch(data,"session",bridge,auth,settings)
                self.assertEqual(err.exception.status,status)
            bridge.assert_not_called()
            fetch.assert_not_called()
            bridge.return_value={"claimed":False}
            with self.assertRaises(g.Problem) as err:
                g.dispatch(request,"session",bridge,auth,{**env,FLAG:"1"})
            self.assertEqual(err.exception.status,429)
            fetch.assert_not_called()
            self.assertEqual(bridge.call_args.args,("ncbi_pmc_lease_claim",))
            bridge.reset_mock()
            bridge.side_effect=[{"claimed":True},{"released":True}]
            fetch.return_value=b"approved public XML fixture"
            extract.return_value=("Education","https://creativecommons.org/licenses/by/4.0/",
                "Education excerpt",[{"start":0,"text":"Education excerpt"}],[])
            result=g.dispatch(request,"session",bridge,auth,{**env,FLAG:"1"})
            fetch.assert_called_once_with("PMC9992853")
            self.assertEqual([c.args[0] for c in bridge.call_args_list],["ncbi_pmc_lease_claim","ncbi_pmc_lease_finish"])
            self.assertEqual(bridge.call_args_list[0].kwargs,bridge.call_args_list[1].kwargs)
            self.assertEqual(result["storage"],"none")
            self.assertEqual(result["receipt"]["method"],"ncbi_pmc_oai_getrecord")

    def test_ncbi_sql_lease_keeps_global_slot_and_stale_release_cannot_unlock(self):
        import re
        import sqlite3
        from pathlib import Path
        worker=Path(__file__).resolve().parents[2]/"backend/cloudflare"
        source=(worker/"worker-google.mjs").read_text(encoding="utf-8")
        claim=re.search(r"`(INSERT INTO office_ncbi_pmc_lease[^`]+)`",source)[1]
        finish=re.search(r"`(UPDATE office_ncbi_pmc_lease[^`]+)`",source)[1]
        with sqlite3.connect(":memory:") as db:
            db.executescript((worker/"migration-ncbi-pmc-lease.sql").read_text(encoding="utf-8"))
            self.assertEqual(db.execute(claim,("one","a",290,100)).fetchone(),(1,))
            self.assertIsNone(db.execute(claim,("two","b",291,101)).fetchone())
            self.assertIsNone(db.execute(finish,(102,"two","a",101)).fetchone())
            self.assertEqual(db.execute(finish,(102,"one","a",101)).fetchone(),(1,))
            self.assertIsNone(db.execute(claim,("two","b",291,101)).fetchone())
            self.assertEqual(db.execute(claim,("two","b",292,102)).fetchone(),(1,))
            self.assertIsNone(db.execute(finish,(104,"one","a",103)).fetchone())
            self.assertIsNone(db.execute(claim,("one","c",480,290)).fetchone())
            self.assertEqual(db.execute(claim,("one","c",482,292)).fetchone(),(1,))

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
