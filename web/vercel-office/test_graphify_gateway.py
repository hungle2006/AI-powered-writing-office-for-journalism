import unittest
import json
from unittest.mock import Mock, MagicMock, patch
import graphify_gateway as g
OWNER="owner@example.test"
def sample():
 return {"schema":"office.graphify.web.v1","commit":"a"*40,"created_at":"2026-12-14T12:00:00Z","graphify_version":"0.9.130","total_nodes":2,"total_edges":1,"nodes":[["foo","web/vercel-office/foo.py",1,0],["bar","backend/bar.mjs",2,1]],"edges":[[0,1,"EXTRACTED","calls"]],"changed":["web/vercel-office/foo.py"]}
class GraphifyGateway(unittest.TestCase):
 def test_owner_and_exact_request_before_network(self):
  fetch=Mock(return_value=sample());bridge=Mock(return_value={"user":{"email":"other","id":"owner"}})
  for data,session,code in [({"action":"graphify_snapshot","url":"https://evil.test"},"s",400),({"action":"graphify_snapshot"},None,401),({"action":"graphify_snapshot"},"s",403)]:
   with self.assertRaises(g.Problem) as e:g.dispatch(data,session,bridge,OWNER,fetcher=fetch)
   self.assertEqual(e.exception.status,code)
  fetch.assert_not_called()
  bridge.return_value={"user":{"email":OWNER,"id":"owner"}}
  r=g.dispatch({"action":"graphify_snapshot"},"s",bridge,OWNER,fetcher=fetch,env={"VERCEL_GIT_COMMIT_SHA":"a"*40})
  self.assertEqual(r["freshness"],"match");fetch.assert_called_once()
 def test_default_fetch_validates_once_and_injected_fetcher_is_validated(self):
  bridge=Mock(return_value={"user":{"email":OWNER,"id":"owner"}})
  response=MagicMock()
  response.__enter__.return_value.read.return_value=json.dumps(sample()).encode()
  opener=Mock();opener.open.return_value=response
  with patch.object(g,"build_opener",return_value=opener),patch.object(g,"validate",wraps=g.validate) as validate:
   self.assertEqual(g.dispatch({"action":"graphify_snapshot"},"s",bridge,OWNER)["snapshot"],sample())
   validate.assert_called_once()
  with self.assertRaises(g.Problem):
   g.dispatch({"action":"graphify_snapshot"},"s",bridge,OWNER,fetcher=lambda: {"schema":"invalid"})

 def test_native_control_validation_parity(self):
  for value in [None,True,1,[],{},'',*[chr(i) for i in range(256)],'Việt 😀','\ud800','\uffff']:
   expected=isinstance(value,str) and 0<len(value)<=40 and not any(ord(c)<32 or ord(c)==127 for c in value)
   self.assertEqual(g.valid_text(value,40),expected)
 def test_malformed(self):
  for change in ({"commit":"bad"},{"nodes":[["x","../bad",1,0]]},{"edges":[[0,8,"EXTRACTED","calls"]]},{"changed":["/private"]}):
   with self.assertRaises(g.Problem):g.validate({**sample(),**change})
if __name__=="__main__":unittest.main()
