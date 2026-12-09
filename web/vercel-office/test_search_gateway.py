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
    def test_fixed_https_origin(self):
        for url in ("http://search.example.org","https://search.example.org/path","https://user@search.example.org","https://127.0.0.1","https://search.example.org:8443","https://search.internal"):
            with self.assertRaises(g.Problem):g.configuration({**ENV,"OFFICE_SEARCH_URL":url})
