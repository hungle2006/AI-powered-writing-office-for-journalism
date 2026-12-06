"""Compatibility patch for historical sources; canonical gateway is already wired."""
from pathlib import Path
p=Path("api/cloud.py")
s=p.read_text(encoding="utf-8")
anchor=' if not t:raise Problem(401,"Cần đăng nhập")\n'
route=''' if action in ("ai_account_status","ai_account_get","ai_account_run","ai_account_history","ai_account_task","ai_account_decide","ai_account_overview","ai_account_vault_list","ai_account_vault_save","ai_account_workflow_list","ai_account_workflow_create","ai_account_workflow_get","ai_account_workflow_preview","ai_account_workflow_step"):
  try:return dispatch_account(d,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
'''
assert s.count(anchor)==1, "Cloud auth anchor differs; stop build"
assert 'Path=/api/cloud;' in s and 'origin!="https://"+host' in s, "Cloud origin/cookie policy differs; stop build"
if "from account_ai import" in s:
 assert s.count(route)==1 and anchor+route in s, "Account route is partial or misplaced; stop build"
 compile(s,str(p),"exec")
 print("Canonical account AI route already wired; no changes")
 raise SystemExit(0)
assert 'dispatch_account' not in s, "Partial account gateway; stop build"
s=s.replace('from editorial import execute','from editorial import execute\nfrom account_ai import dispatch_account, Problem as AccountProblem',1)
s=s.replace(anchor,anchor+route,1)
p.write_text(s,encoding="utf-8")
compile(s,str(p),"exec")
print("Account AI uses existing Cloud session cookie; no cookie scope change")
