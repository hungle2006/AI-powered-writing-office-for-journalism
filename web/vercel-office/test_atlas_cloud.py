import hashlib,hmac,io,json,unittest
from unittest.mock import patch
from account_ai import dispatch_account,Problem
import atlas_cloud
from decision_engine import PRESETS
OWNER="11111111-1111-1111-1111-111111111111"
REQ="22222222-2222-2222-2222-222222222222"
NOW=1796700000
KEY="a"*64
ENV={"VERCEL_ENV":"production","OFFICE_INTELLIGENCE_ENABLED":"1","OFFICE_INTELLIGENCE_FREE_CONFIRMED":"1","OFFICE_INTELLIGENCE_OWNER_ID":OWNER,"OFFICE_INTELLIGENCE_ENDPOINT":"https://office-ai-cloud.fixture.workers.dev/v1/decide","OFFICE_INTELLIGENCE_SIGNING_KEY":KEY,"OFFICE_INTELLIGENCE_APPROVED_UNTIL":str(NOW+3600)}
class Atlas(unittest.TestCase):
 def setUp(self):self.email=atlas_cloud.OWNER_EMAIL;self.calls=[]
 def bridge(self,action,**kw):
  self.calls.append(action)
  if action=="status":return {"user":{"id":OWNER,"email":self.email}}
  raise AssertionError(action)
 def decide(self,env=None,**kw):
  return dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":"Viết bài báo khoa học","engine":"clef","free":True,"clef_consent":True,"request_id":REQ,**kw},"fixture",self.bridge,env or {},lambda:NOW)
 def test_disabled_wrong_email_preview_expired_or_bad_url(self):
  with patch.object(atlas_cloud,"transport") as t:
   for env in ({},{**ENV,"VERCEL_ENV":"preview"},{**ENV,"OFFICE_INTELLIGENCE_FREE_CONFIRMED":"0"},{**ENV,"OFFICE_INTELLIGENCE_APPROVED_UNTIL":str(NOW)},{**ENV,"OFFICE_INTELLIGENCE_ENDPOINT":"https://example.com/v1/decide"},{**ENV,"OFFICE_INTELLIGENCE_OWNER_ID":REQ}):
    with self.subTest(env=env),self.assertRaises(Problem):self.decide(env)
   self.email="other@example.com"
   with self.assertRaises(Problem):self.decide(ENV)
   self.email=atlas_cloud.OWNER_EMAIL
   with self.assertRaises(Problem):self.decide(ENV,clef_consent=False)
   with self.assertRaises(Problem):self.decide(ENV,free=False)
   t.assert_not_called()
 def test_status_checks_exact_email(self):
  for email,expected in [(atlas_cloud.OWNER_EMAIL,True),("other@example.com",False)]:
   self.email=email
   r=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,ENV,lambda:NOW)
   self.assertEqual(r["clefEnabled"],expected)
 def test_status_reports_expired_free_permission_only_to_verified_owner(self):
  for expiry,email,expected in ((NOW-1,atlas_cloud.OWNER_EMAIL,"approval_expired"),
                               (NOW,atlas_cloud.OWNER_EMAIL,"approval_expired"),
                               (NOW+1,atlas_cloud.OWNER_EMAIL,"ready"),
                               (NOW+31*86400+1,atlas_cloud.OWNER_EMAIL,"unavailable"),
                               ("not-a-date",atlas_cloud.OWNER_EMAIL,"unavailable"),
                               (NOW-1,"other@example.com","unavailable")):
   with self.subTest(expiry=expiry,email=email),patch.object(atlas_cloud,"transport") as send:
    self.email=email
    env={**ENV,"OFFICE_INTELLIGENCE_APPROVED_UNTIL":str(expiry)}
    result=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,env,lambda:NOW)
    self.assertEqual(result.get("clefStatus"),expected)
    self.assertEqual(result["clefEnabled"],expected=="ready")
    self.assertNotIn(ENV["OFFICE_INTELLIGENCE_ENDPOINT"],str(result))
    send.assert_not_called()

 def test_signed_transport_and_no_retry(self):
  class Response(io.BytesIO):
   def __enter__(self):return self
   def __exit__(self,*args):self.close()
  response={"status":"ready","source":"clef","advisory":True,"preset":"science","confidence":.91,"request_id":REQ,"recorded":True}
  with patch.object(atlas_cloud,"build_opener") as op:
   op.return_value.open.return_value=Response(json.dumps(response).encode())
   r=self.decide(ENV);self.assertEqual(r["roles"],list(PRESETS["science"]))
   req=op.return_value.open.call_args.args[0];self.assertEqual(req.full_url,ENV["OFFICE_INTELLIGENCE_ENDPOINT"])
   self.assertEqual(req.get_header("User-agent"),atlas_cloud.USER_AGENT)
   body=json.loads(req.data);self.assertEqual(set(body),{"owner_id","request_id","goal","consent"});self.assertEqual(body["owner_id"],OWNER)
   expected=hmac.new(bytes.fromhex(KEY),b"atlas.v1\nPOST\n/v1/decide\n"+str(NOW).encode()+b"\n"+req.data,hashlib.sha256).hexdigest()
   self.assertEqual(req.get_header("X-atlas-signature"),expected)
   op.return_value.open.assert_called_once()
  with patch.object(atlas_cloud,"transport",side_effect=TimeoutError("private")) as t:
   result=self.decide(ENV);self.assertEqual(result["status"],"review");self.assertNotIn("private",str(result));t.assert_called_once()
 def test_reject_bad_response(self):
  class Response(io.BytesIO):
   def __enter__(self):return self
   def __exit__(self,*args):self.close()
  base={"status":"ready","source":"clef","advisory":True,"preset":"science","confidence":.91,"request_id":REQ,"recorded":True}
  for edit in ({"request_id":OWNER},{"confidence":.2},{"preset":"other"},{"recorded":False},{"source":"jev"}):
   with self.subTest(edit=edit),patch.object(atlas_cloud,"build_opener") as op:
    op.return_value.open.return_value=Response(json.dumps({**base,**edit}).encode())
    self.assertEqual(self.decide(ENV)["status"],"review")
    op.return_value.open.assert_called_once()

 def test_provider_limit_is_reported_without_retry(self):
  from urllib.error import HTTPError
  with patch.object(atlas_cloud,"transport",side_effect=HTTPError(ENV["OFFICE_INTELLIGENCE_ENDPOINT"],429,"private",{},io.BytesIO(b"private"))) as t:
   result=self.decide(ENV);self.assertEqual(result["status"],"review");self.assertIn("07:00",result["message"]);self.assertNotIn("private",str(result));t.assert_called_once()
