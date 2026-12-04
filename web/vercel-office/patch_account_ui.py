"""Preview replaces operator-token panel with account-scoped gateway; legacy route cannot bypass quota."""
from pathlib import Path
p=Path("public/ai-settings.html")
s=p.read_text(encoding="utf-8")
old='<label for="live-token">Mã truy cập AI riêng (không lưu)</label><input id="live-token" type="password" autocomplete="off" maxlength="512" placeholder="Mã OFFICE_AI_ACCESS_TOKEN">'
assert s.count(old)==1
s=s.replace(old,'<p>Đăng nhập bằng tài khoản Cloud được cấp quyền. <a href="./cloud.html">Mở Cloud</a></p><button id="live-refresh" type="button">Kiểm tra tài khoản và quota</button>',1)
s=s.replace('Kết nối AI thật · kiểm thử riêng','Kết nối AI theo tài khoản · Preview',1)
s=s.replace('id="live-run" type="button"','id="live-run" type="button" disabled',1)
s=s.replace('</button><pre id="live-result"', '</button><button id="live-check" type="button" disabled>Kiểm tra trạng thái yêu cầu</button><pre id="live-result"',1)
assert s.count('./live-ai.mjs?v=20261204')==1
s=s.replace('./live-ai.mjs?v=20261204','./account-ai.mjs?v=1',1)
for x in ('live-refresh','live-check','live-run'):assert s.count('id="'+x+'"')==1
assert 'id="live-token"' not in s
p.write_text(s,encoding="utf-8")
# Disable direct provider execution in this preview. Existing production untouched.
p=Path("api/ai-live.py")
a=p.read_text(encoding="utf-8")
assert ' def do_POST(self):' in a
a=a[:a.index(' def do_POST(self):')]+''' def do_POST(self):
  self.reply(403,{"error":"Sử dụng luồng AI qua tài khoản Cloud; API trực tiếp đã khóa trong Preview"})
 def log_message(self,*args):pass
'''
a=a.replace('len(os.getenv("OFFICE_AI_ACCESS_TOKEN",""))>=32','False')
p.write_text(a,encoding="utf-8")
compile(a,str(p),"exec")
print("Account UI uses session-bound route; direct operator endpoint disabled in preview")
