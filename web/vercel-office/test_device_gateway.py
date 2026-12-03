import unittest
from device_gateway import dispatch_device,Problem
class Devices(unittest.TestCase):
 def setUp(self):self.calls=[]
 def bridge(self,action,**kwargs):
  self.calls.append((action,kwargs));return {"device":{"id":"test"}}
 def run_action(self,data,session="hash",enabled=True):return dispatch_device(data,session,self.bridge,{"OFFICE_DEVICE_ENABLED":"1"} if enabled else {})
 def test_disabled(self):
  with self.assertRaises(Problem):self.run_action({"action":"device_list"},enabled=False)
  self.assertFalse(self.calls)
 def test_owner_required(self):
  with self.assertRaises(Problem):self.run_action({"action":"device_begin","label":"PC"},None)
  self.assertFalse(self.calls)
 def test_pair_hash_only(self):
  r=self.run_action({"action":"device_begin","label":"PC"})
  self.assertEqual(len(r["pair_code"]),43);self.assertEqual(len(self.calls[0][1]["code_hash"]),64);self.assertNotIn(r["pair_code"],str(self.calls))
 def test_redeem_hash_only(self):
  r=self.run_action({"action":"device_redeem","pair_code":"x"*43},None)
  self.assertEqual(len(r["device_token"]),43);self.assertNotIn(r["device_token"],str(self.calls));self.assertNotIn("x"*43,str(self.calls))
 def test_no_arbitrary_actions(self):
  with self.assertRaises(Problem):self.run_action({"action":"read_file","path":"C:/secret.txt"},None)
  self.assertFalse(self.calls)
 def test_heartbeat_validation(self):
  with self.assertRaises(Problem):self.run_action({"action":"device_heartbeat","device_token":"x"*43,"activity":"shell"},None)
  self.assertFalse(self.calls)
