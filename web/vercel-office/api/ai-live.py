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
  self.reply(200,{"mode":"restricted","enabled":False,"providers":["Groq","Google Gemini","OpenRouter Free"],"freeOnly":True})
 def do_POST(self):
  self.reply(403,{"error":"Sử dụng AI theo tài khoản Cloud; API quản trị trực tiếp đã khóa."})
 def log_message(self,*args):pass
