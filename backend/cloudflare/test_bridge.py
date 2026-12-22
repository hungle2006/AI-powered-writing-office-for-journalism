import importlib.util, pathlib, unittest, os, json, io
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError
path=pathlib.Path(__file__).resolve().parents[2]/'web/vercel-office/api/cloud.py'
spec=importlib.util.spec_from_file_location('office_gateway',path)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class FakeResponse:
 def __init__(self):
  self.headers=Message();self.headers['Content-Type']='application/json'
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,n):return b'{"configured":true}'
class BridgeTests(unittest.TestCase):
 def setUp(self):
  self.identity=m.identity.set('test-oidc-placeholder')
  self.env=patch.dict(os.environ,{'OFFICE_WORKER_URL':'https://office-preview.example.workers.dev','OFFICE_WORKER_KEEPALIVE_ENABLED':'0'});self.env.start()
 def tearDown(self):
  self.env.stop();m.identity.reset(self.identity)
 def test_headers_and_no_redirect(self):
  with patch.object(m.opener,'open',return_value=FakeResponse()) as p:
   self.assertTrue(m.bridge('health')['configured'])
   req=p.call_args.args[0]
   self.assertEqual(req.get_header('User-agent'),m.USER_AGENT)
   self.assertEqual(req.get_header('Authorization'),'Bearer test-oidc-placeholder')
   self.assertEqual(req.get_header('Accept'),'application/json')
   self.assertEqual(req.full_url,'https://office-preview.example.workers.dev/internal')
  self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,'',{},'https://other.example'))
 def check_error(self,ctype,body,expected):
  headers=Message();headers['Content-Type']=ctype
  e=HTTPError('https://office-preview.example.workers.dev/internal',403,'Forbidden',headers,io.BytesIO(body))
  with patch.object(m.opener,'open',side_effect=e):
   with self.assertRaises(m.Problem) as cm:m.bridge('health')
   self.assertEqual(cm.exception.status,502);self.assertIn(expected,cm.exception.message)
 def test_edge(self):self.check_error('text/plain',b'error code: 1010','edge')
 def test_worker(self):self.check_error('application/json',b'{"error":"Forbidden"}','danh tính dịch vụ')
if __name__=='__main__':unittest.main()
