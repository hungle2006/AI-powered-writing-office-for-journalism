from http.server import BaseHTTPRequestHandler
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editorial import execute
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        status=200
        try:
            origin=self.headers.get("Origin");host=self.headers.get("Host","")
            allowed=("https://"+host,) if os.getenv("VERCEL_ENV")=="production" else ("https://"+host,"http://"+host)
            if origin and origin not in allowed:raise ValueError("Origin không hợp lệ")
            if self.headers.get_content_type()!="application/json":raise ValueError("JSON required")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=220000:raise ValueError("Dữ liệu quá lớn")
            result=execute(json.loads(self.rfile.read(n)))
        except (ValueError,TypeError):status=400;result={"error":"Dữ liệu không hợp lệ. Kiểm tra chủ đề và tài liệu nguồn."}
        except Exception:status=500;result={"error":"Quy trình chưa hoàn tất."}
        body=json.dumps(result,ensure_ascii=False).encode("utf-8");self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
