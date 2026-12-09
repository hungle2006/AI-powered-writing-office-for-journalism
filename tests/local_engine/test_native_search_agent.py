import os
import tempfile
import unittest
from pathlib import Path
from services.search_engine.engine import Engine
from services.search_engine.agent_bridge import prepare,run
from services.local_engine.queue import Queue

class Gateway:
    def __init__(self,unknown=False):
        self.calls=0
        self.unknown=unknown
    def verified_owner(self):
        return "owner-test"
    def execute(self,request_id,payload):
        self.calls+=1
        import re
        ids=re.findall(r'"evidence_id": "(web-[^"]+)"',payload["task"])
        return {"status":"completed","request_id":request_id,"role":"sofia",
                "text":"Ghi chú ["+("web-fake" if self.unknown else ids[0])+"]"}

@unittest.skipUnless(os.name=="posix","Existing queue POSIX safety policy")
class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=Engine(Path(self.tmp.name)/"search.db")
        self.queue=Queue(Path(self.tmp.name)/"queue.db")
        self.engine.enqueue("https://example.org/")
        def fetch(url):
            if url.endswith("robots.txt"):return 404,"text/plain",b""
            return 200,"text/html",b"<title>Research</title><p>education and science</p>"
        self.engine.crawl(1,0,transport=fetch,sleep=lambda _:None)
        self.primary={"provider":"Groq","model":"example-model","connection":"vault-sofia-primary"}
    def tearDown(self):
        self.queue.close()
        self.engine.close()
        self.tmp.cleanup()
    def test_consent_and_no_replay(self):
        gateway=Gateway()
        with self.assertRaises(PermissionError):
            run(self.queue,gateway,"request-a",self.engine,"education",self.primary,"wrong")
        self.assertEqual(gateway.calls,0)
        consent=prepare(self.engine,"education",self.primary)["authorization_sha256"]
        a=run(self.queue,gateway,"request-a",self.engine,"education",self.primary,consent)
        b=run(self.queue,gateway,"request-a",self.engine,"education",self.primary,consent)
        self.assertEqual(a["id"],b["id"])
        self.assertEqual(gateway.calls,1)
        self.assertEqual(a["status"],"waiting_approval")
    def test_unknown_citation_pauses(self):
        gateway=Gateway(True)
        consent=prepare(self.engine,"education",self.primary)["authorization_sha256"]
        a=run(self.queue,gateway,"request-b",self.engine,"education",self.primary,consent)
        self.assertEqual(a["status"],"paused")
    def test_empty_corpus_evidence(self):
        with self.assertRaises(ValueError):
            prepare(self.engine,"nonexistentword",self.primary)
