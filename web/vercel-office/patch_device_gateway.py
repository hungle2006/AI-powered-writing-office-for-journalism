"""Compatibility patch for historical sources; canonical gateway is already wired."""
from pathlib import Path
p=Path("api/cloud.py");s=p.read_text(encoding="utf-8")
anchor=' action=d.get("action");t=token(h)\n'
route=''' if action in OWNER_ACTIONS or action in DEVICE_ACTIONS:
  try:return dispatch_device(d,t,bridge)
  except DeviceProblem as e:raise Problem(e.status,str(e)) from None
'''
assert s.count(anchor)==1 and 'from account_ai import' in s and 'Path=/api/cloud;' in s, "Cloud auth/cookie policy differs; stop build"
# HTTP handler already enforces same-origin POST and no-store.
assert 'origin!="https://"+host' in s, "Cloud origin policy differs; stop build"
if "from device_gateway import" in s:
 assert s.count(route)==1 and anchor+route in s, "Device route is partial or misplaced; stop build"
 compile(s,str(p),"exec")
 print("Canonical device gateway already wired; no changes")
 raise SystemExit(0)
assert 'dispatch_device' not in s, "Partial device gateway; stop build"
s=s.replace('from editorial import execute','from editorial import execute\nfrom device_gateway import dispatch_device, OWNER_ACTIONS, DEVICE_ACTIONS, Problem as DeviceProblem',1)
s=s.replace(anchor,anchor+route,1)
compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")
print("Device gateway: existing origin/auth path preserved; device route gated")
