from http.server import BaseHTTPRequestHandler
from pathlib import Path
import json,sys,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_ai import authorized,catalog,execute,Problem
class handler(BaseHTTPRequestHandler):
 def reply(self,status,data):
  payload=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
 def do_GET(self):
  self.reply(200,{"mode":"restricted","enabled":len(os.getenv("OFFICE_AI_ACCESS_TOKEN",""))>=32,"providers":["Groq","Google Gemini","OpenRouter Free"],"freeOnly":True})
 def do_POST(self):
  try:
   host=self.headers.get("Host","")
   if not host or self.headers.get("Origin")!="https://"+host:raise Problem(403,"Nguồn không hợp lệ")
   if not authorized(self.headers.get("Authorization","")):raise Problem(401,"Cần mã truy cập AI riêng của chủ dự án")
   if self.headers.get_content_type()!="application/json":raise Problem(415,"Cần JSON")
   n=int(self.headers.get("Content-Length","0"))
   if not 0<n<=40000:raise Problem(413,"Dữ liệu quá lớn")
   data=json.loads(self.rfile.read(n))
   self.reply(200,execute(data))
  except Problem as e:self.reply(e.status,{"error":str(e)})
  except (ValueError,TypeError):self.reply(400,{"error":"Yêu cầu không hợp lệ"})
  except Exception:self.reply(500,{"error":"Không hoàn tất thao tác"})
 def log_message(self,*args):pass
