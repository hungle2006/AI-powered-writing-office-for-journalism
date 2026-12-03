"""Patch preserved Cloud gateway only for preview; do not widen cookie scope."""
from pathlib import Path
p=Path("api/cloud.py")
s=p.read_text(encoding="utf-8")
anchor=' if not t:raise Problem(401,"Cần đăng nhập")\n'
assert s.count(anchor)==1, "Cloud auth anchor differs; stop build"
assert 'Path=/api/cloud;' in s
s=s.replace('from editorial import execute','from editorial import execute\nfrom account_ai import dispatch_account, Problem as AccountProblem',1)
assert "from account_ai import" in s
s=s.replace(anchor,anchor+''' if action in ("ai_account_status","ai_account_get","ai_account_run"):
  try:return dispatch_account(d,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
''',1)
p.write_text(s,encoding="utf-8")
compile(s,str(p),"exec")
print("Account AI uses existing Cloud session cookie; no cookie scope change")
