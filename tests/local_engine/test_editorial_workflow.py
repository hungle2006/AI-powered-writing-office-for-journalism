import tempfile,unittest
from pathlib import Path
from services.local_engine.editorial_workflow import start,plan
from services.local_engine.queue import Queue
from services.local_engine.files import Denied
S="a"*64
PACK={"schema":"office.evidence.v1","network_used":False,"status":"waiting_approval","source_sha256":S,"facts":[{"id":"ev-"+"b"*64,"sha256":S}]}
class Workflow(unittest.TestCase):
 def test_twelve_roles_pause(self):
  with tempfile.TemporaryDirectory() as d:
   q=Queue(Path(d)/"state.sqlite")
   try:
    p=start(q,"owner","key",PACK,"academic","Topic")
    self.assertEqual(len(p["tasks"]),12);self.assertEqual(p["status"],"paused")
    self.assertEqual(sum(t["status"]=="completed" for t in p["tasks"]),3)
    self.assertFalse(p["network_used"]);self.assertNotIn("checkpoint",p["tasks"][0])
    self.assertEqual(start(q,"owner","key",PACK,"academic","Topic")["id"],p["id"])
   finally:q.close()
 def test_wrong_hash(self):
  with self.assertRaises(Denied):plan({**PACK,"source_sha256":"c"*64},"academic","Topic")
 def test_no_external_permission(self):
  self.assertEqual(sum(t["kind"]=="external" for t in plan(PACK,"journalism","Topic")),6)
