import copy,io,unittest
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError,URLError
import downloads
P=downloads.PIN
def release():
 return {"id":P["release_id"],"tag_name":P["tag"],"target_commitish":P["commit"],"draft":False,"published_at":"2026-12-04T00:00:00Z","assets":[{"id":999,"name":"old-3d.zip","state":"uploaded"},{"id":P["asset_id"],"name":P["name"],"state":"uploaded","size":P["size_bytes"],"digest":"sha256:"+P["sha256"],"browser_download_url":P["download_url"]}]}
class Tests(unittest.TestCase):
 def test_exactly_one_pinned_installer(self):
  result=downloads.Catalog(release,lambda:100).list(1)
  self.assertEqual(result["schema"],"office.downloads.v2");self.assertFalse(result["has_more"]);self.assertEqual(len(result["items"]),1);self.assertEqual(result["items"][0]["download_url"],P["download_url"])
 def test_windows_ci_receipt_is_scoped_to_exact_installer(self):
  item=downloads.selected_installer(release())
  self.assertEqual(item["windows_ci_smoke_run_id"],P["windows_ci_smoke"]["workflow_run_id"])
  self.assertFalse(item["clean_machine_verified"])
  self.assertFalse(item["signed"])
  for receipt in (None,{"installer_sha256":"0"*64,"workflow_run_id":123},
                  {"installer_sha256":P["sha256"],"workflow_run_id":True},
                  {"installer_sha256":P["sha256"],"workflow_run_id":2**53}):
   with self.subTest(receipt=receipt),patch.dict(downloads.PIN,windows_ci_smoke=receipt):
    self.assertNotIn("windows_ci_smoke_run_id",downloads.selected_installer(release()))
 def test_wrong_release_or_draft(self):
  for key,val in [("id",1),("target_commitish","a"*40),("draft",True),("tag_name","other")]:
   with self.subTest(key=key),self.assertRaises(downloads.Problem):downloads.selected_installer({**release(),key:val})
 def test_wrong_asset(self):
  for key,val in [("id",123),("name","old.exe"),("size",1),("digest","sha256:"+"0"*64),("state","new"),("browser_download_url","https://evil.invalid/x.exe")]:
   r=release();r["assets"][1][key]=val
   with self.subTest(key=key),self.assertRaises(downloads.Problem):downloads.selected_installer(r)
 def test_no_fallback_on_error_or_expired_cache(self):
  now=[100];calls=[]
  def fetch():
   calls.append(1)
   if len(calls)>1:raise downloads.Problem(503,"network")
   return release()
  c=downloads.Catalog(fetch,lambda:now[0]);c.list(1);c.list(1);self.assertEqual(len(calls),1);now[0]+=301
  for _ in range(2):
   with self.assertRaises(downloads.Problem):c.list(1)
  self.assertEqual(len(calls),2)
 def test_auth_each_request(self):
  calls=[];c=downloads.Catalog(release,lambda:100)
  def bridge(action,**kwargs):calls.append((action,kwargs));return {"user":{"id":"owner"}}
  for _ in range(2):downloads.dispatch_downloads({"action":"downloads_list"},"hash",bridge,catalog=c)
  self.assertEqual(calls,[("status",{"token_hash":"hash"})]*2)
 def test_unauthorized_and_pagination(self):
  c=downloads.Catalog(lambda:self.fail("network before auth"))
  with self.assertRaises(downloads.Problem):downloads.dispatch_downloads({"action":"downloads_list"},"hash",lambda *a,**k:{"user":None},catalog=c)
  for page in (0,2,True,"1"):
   with self.assertRaises(downloads.Problem):downloads.dispatch_downloads({"action":"downloads_list","page":page},"hash",lambda *a,**k:{"user":{"id":"owner"}},catalog=c)
 def test_fixed_metadata_url(self):
  response=io.BytesIO(b"{}");response.headers=Message();response.headers["Content-Type"]="application/json"
  with patch("downloads.build_opener") as opener:
   opener.return_value.open.return_value=response;downloads.fetch_metadata()
   req=opener.return_value.open.call_args.args[0];self.assertEqual(req.full_url,downloads.API+"/releases/tags/"+P["tag"]);self.assertIsNone(req.get_header("Authorization"))
 def test_transport_failure_no_private_error(self):
  with patch("downloads.build_opener") as opener:
   opener.return_value.open.side_effect=URLError("secret")
   with self.assertRaises(downloads.Problem) as e:downloads.fetch_metadata()
   self.assertNotIn("secret",str(e.exception))
if __name__=="__main__":unittest.main()
