"""Catalog contracts with synthetic metadata and local transport fixtures only."""
from copy import deepcopy
from email.message import Message
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError,URLError
import downloads

NOW=1796380000
SHA="a"*40
RELEASE={"id":1,"tag_name":"v0.31.0","draft":False,"prerelease":True,"target_commitish":"main","published_at":"2026-12-04T00:00:00Z","assets":[{"id":11,"name":"Office.exe","state":"uploaded","size":1000,"browser_download_url":downloads.WEB+"/releases/download/v0.31.0/Office.exe"}]}
RUN={"id":2,"name":"Windows desktop build","head_sha":SHA,"head_branch":"work/test","created_at":"2026-12-04T00:00:00Z","status":"completed","conclusion":"failure"}
ARTIFACT={"id":21,"name":"windows-installer","size_in_bytes":2000,"expired":False,"expires_at":"2026-12-05T00:00:00Z","created_at":"2026-12-04T00:00:00Z","archive_download_url":"https://untrusted.invalid/ignored","workflow_run":{"id":2,"head_sha":SHA,"head_branch":"work/test"}}

def metadata(section,page):
 return deepcopy({"releases":[RELEASE],"artifacts":{"total_count":1,"artifacts":[ARTIFACT]},"runs":{"total_count":1,"workflow_runs":[RUN]}}[section])

class CatalogTests(unittest.TestCase):
 def setUp(self):self.now=NOW;self.calls=[];self.fail=False
 def fetch(self,section,page):
  self.calls.append((section,page))
  if self.fail:raise downloads.Problem(503,"private upstream details")
  return metadata(section,page)
 def catalog(self):return downloads.Catalog(self.fetch,lambda:self.now)
 def test_release_preferred_real_urls_and_unknown_commit_stays_unknown(self):
  result=self.catalog().list(1)
  release,artifact=result["items"]
  self.assertEqual(release["source"],"release");self.assertEqual(release["version"],"v0.31.0")
  self.assertIsNone(release["commit"]);self.assertEqual(release["commit_ref"],"main")
  self.assertFalse(release["requires_github_login"]);self.assertTrue(release["download_url"].endswith("/Office.exe"))
  self.assertTrue(artifact["requires_github_login"]);self.assertEqual(artifact["commit"],SHA)
  self.assertEqual(artifact["download_url"],downloads.WEB+"/actions/runs/2/artifacts/21")
  self.assertEqual(artifact["run_conclusion"],"failure")
  self.assertEqual(artifact["status"],"available") # File availability does not assert build success.
 def test_release_link_must_match_fixed_repo_tag_and_filename(self):
  urls=("https://evil.example/file.exe",downloads.WEB+".evil/releases/download/v0.31.0/Office.exe",downloads.WEB+"/releases/download/other/Office.exe",downloads.WEB+"/releases/download/v0.31.0/Office.exe?redirect=https://evil.example","https://github.com@evil.example/file.exe","\n"+RELEASE["assets"][0]["browser_download_url"])
  for url in urls:
   release=deepcopy(RELEASE);release["assets"][0]["browser_download_url"]=url
   with self.subTest(url=url):
    item=downloads.normalize([release],[],[],NOW,1)["items"][0]
    self.assertEqual(item["status"],"unavailable");self.assertIsNone(item["download_url"])
 def test_expired_and_unknown_expiry_never_offer_download(self):
  for changes,status in (({"expired":True},"expired"),({"expires_at":"2026-01-01T00:00:00Z"},"expired"),({"expires_at":None},"unavailable")):
   with self.subTest(changes=changes):
    item=downloads.normalize([],[{**ARTIFACT,**changes}],[],NOW,1)["items"][0]
    self.assertEqual(item["status"],status);self.assertIsNone(item["download_url"])
 def test_cache_is_bounded_and_returns_independent_copies(self):
  catalog=self.catalog();first=catalog.list(1);first["items"].clear()
  self.assertEqual(len(catalog.list(1)["items"]),2);self.assertEqual(len(self.calls),3)
  for page in range(2,8):catalog.list(page)
  self.assertEqual(len(catalog.cache),5);self.assertNotIn(1,catalog.cache)
 def test_expiry_is_rechecked_on_cache_hits(self):
  expires=downloads._epoch(ARTIFACT["expires_at"])
  self.now=expires-10;catalog=self.catalog();catalog.list(1)
  self.now=expires+1
  # A retained public snapshot must not advertise an expired artifact while offline.
  self.fail=True;result=catalog.list(1)
  self.assertEqual(result["items"][1]["status"],"expired");self.assertIsNone(result["items"][1]["download_url"])
 def test_stale_catalog_is_explicit_and_error_backoff_prevents_hammering(self):
  catalog=self.catalog();catalog.list(1);self.now+=301;self.fail=True
  result=catalog.list(1);self.assertTrue(result["stale"]);self.assertTrue(result["warnings"])
  self.assertEqual(len(self.calls),6);catalog.list(1);self.assertEqual(len(self.calls),6)
  self.now+=3601
  with self.assertRaises(downloads.Problem):catalog.list(1)
 def test_total_failure_has_no_fabricated_items_and_is_cached_briefly(self):
  self.fail=True;catalog=self.catalog()
  for _ in range(2):
   with self.assertRaises(downloads.Problem) as err:catalog.list(1)
   self.assertEqual(err.exception.status,503);self.assertNotIn("private",str(err.exception))
  self.assertEqual(len(self.calls),3)
 def test_partial_error_is_visible(self):
  def partial(section,page):
   if section=="releases":raise downloads.Problem(503,"upstream")
   return metadata(section,page)
  result=downloads.Catalog(partial,lambda:NOW).list(1)
  self.assertTrue(result["limited"]);self.assertEqual(len(result["items"]),1);self.assertTrue(result["warnings"])
 def test_invalid_metadata_never_becomes_a_package(self):
  def malformed(section,page):return {"artifacts":["invalid"],"workflow_runs":"invalid"}
  with self.assertRaises(downloads.Problem):downloads.Catalog(malformed,lambda:NOW).list(1)
 def test_empty_repository_does_not_invent_packages(self):
  def empty(section,page):return [] if section=="releases" else {"total_count":0,"artifacts":[],"workflow_runs":[]}
  result=downloads.Catalog(empty,lambda:NOW).list(1)
  self.assertEqual(result["items"],[]);self.assertEqual(result["runs"],[])
 def test_pagination_is_explicit_and_capped(self):
  def paged(section,page):
   value=metadata(section,page)
   if section!="releases":value["total_count"]=1001
   return value
  catalog=downloads.Catalog(paged,lambda:NOW)
  self.assertTrue(catalog.list(1)["has_more"]);self.assertTrue(catalog.list(1)["limited"])
  self.assertFalse(catalog.list(10)["has_more"]);self.assertTrue(catalog.list(10)["limited"])

class AuthTests(unittest.TestCase):
 def test_session_verified_on_each_request_even_cache_hit(self):
  catalog=downloads.Catalog(metadata,lambda:NOW);calls=[]
  def bridge(action,**kwargs):calls.append((action,kwargs));return {"user":{"id":"verified-owner"}}
  for _ in range(2):downloads.dispatch_downloads({"action":"downloads_list","owner":"untrusted"},"session-hash",bridge,catalog=catalog)
  self.assertEqual(calls,[("status",{"token_hash":"session-hash"})]*2)
 def test_auth_failure_never_fetches_metadata(self):
  catalog=downloads.Catalog(lambda *args:self.fail("Network before authentication"))
  for session,identity in ((None,{"user":{"id":"x"}}),("hash",{"user":None}),("hash",{"user":{"id":""}})):
   with self.subTest(session=session),self.assertRaises(downloads.Problem) as err:
    downloads.dispatch_downloads({"action":"downloads_list"},session,lambda *args,**kwargs:identity,catalog=catalog)
   self.assertEqual(err.exception.status,401)
 def test_input_cannot_select_upstream_url_or_invalid_page(self):
  catalog=downloads.Catalog(metadata,lambda:NOW)
  for page in (True,0,-1,11,"1"):
   with self.subTest(page=page),self.assertRaises(downloads.Problem):downloads.dispatch_downloads({"action":"downloads_list","page":page},"hash",lambda *a,**k:{"user":{"id":"owner"}},catalog=catalog)

class TransportTests(unittest.TestCase):
 def test_response_byte_budget_and_content_type(self):
  for body,content_type in ((b"x"*2_000_001,"application/json"),(b"[]","text/html"),(b"not-json","application/json")):
   response=io.BytesIO(body);response.headers=Message();response.headers["Content-Type"]=content_type
   with self.subTest(content_type=content_type),patch("downloads.build_opener") as opener:
    opener.return_value.open.return_value=response
    with self.assertRaises(downloads.Problem) as err:downloads.fetch_metadata("releases",1)
    self.assertEqual(err.exception.status,502)
 def test_only_fixed_public_metadata_endpoint_without_authorization(self):
  response=io.BytesIO(b"[]");response.headers=Message();response.headers["Content-Type"]="application/json"
  with patch("downloads.build_opener") as opener:
   opener.return_value.open.return_value=response
   self.assertEqual(downloads.fetch_metadata("releases",1),[])
   request=opener.return_value.open.call_args.args[0]
   self.assertEqual(request.full_url,downloads.API+"/releases?per_page=30&page=1")
   self.assertIsNone(request.get_header("Authorization"));self.assertEqual(request.method,"GET")
   self.assertIsNone(downloads.NoRedirect().redirect_request(None,None,302,"",{},"https://evil.example"))
 def test_unknown_endpoints_rejected_before_network(self):
  with patch("downloads.build_opener") as opener:
   for section in ("https://evil.example","../secrets"):
    with self.assertRaises(downloads.Problem):downloads.fetch_metadata(section,1)
   opener.assert_not_called()
 def test_rate_limit_and_transport_failures_do_not_leak_details(self):
  for failure in (HTTPError("https://api.github.com",429,"secret",{},io.BytesIO(b"secret")),HTTPError("https://api.github.com",302,"secret",{},io.BytesIO(b"secret")),URLError("secret")):
   with patch("downloads.build_opener") as opener:
    opener.return_value.open.side_effect=failure
    with self.assertRaises(downloads.Problem) as err:downloads.fetch_metadata("artifacts",1)
    self.assertNotIn("secret",str(err.exception));self.assertEqual(opener.return_value.open.call_count,1)

if __name__=="__main__":unittest.main()
