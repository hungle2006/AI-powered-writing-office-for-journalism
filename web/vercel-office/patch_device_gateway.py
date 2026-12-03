from pathlib import Path
p=Path("api/cloud.py");s=p.read_text(encoding="utf-8")
anchor=' action=d.get("action");t=token(h)\n'
assert s.count(anchor)==1 and 'from account_ai import' in s and 'Path=/api/cloud;' in s
s=s.replace('from editorial import execute','from editorial import execute\nfrom device_gateway import dispatch_device, OWNER_ACTIONS, DEVICE_ACTIONS, Problem as DeviceProblem',1)
s=s.replace(anchor,anchor+''' if action in OWNER_ACTIONS or action in DEVICE_ACTIONS:
  try:return dispatch_device(d,t,bridge)
  except DeviceProblem as e:raise Problem(e.status,str(e)) from None
''',1)
# HTTP handler already enforces same-origin POST and no-store.
assert 'origin!="https://"+host' in s
compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")
print("Device gateway: existing origin/auth path preserved; device route gated")
