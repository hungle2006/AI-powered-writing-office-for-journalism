from http.server import BaseHTTPRequestHandler
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editorial import execute
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        status=200
        try:
            origins=self.headers.get_all("Origin",[]);hosts=self.headers.get_all("Host",[])
            if len(hosts)!=1 or not hosts[0] or len(origins)!=1 or not origins[0]:raise ValueError("Origin không hợp lệ")
            origin,host=origins[0],hosts[0]
            allowed=("https://"+host,) if os.getenv("VERCEL_ENV")=="production" else ("https://"+host,"http://"+host)
            if origin not in allowed:raise ValueError("Origin không hợp lệ")
            if self.headers.get_all("Transfer-Encoding",[]):raise ValueError("Transfer-Encoding không được hỗ trợ")
            if self.headers.get_content_type()!="application/json":raise ValueError("JSON required")
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit():raise ValueError("Content-Length không hợp lệ")
            n=int(lengths[0])
            if not 0<n<=220000:raise ValueError("Dữ liệu quá lớn")
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Dữ liệu không đầy đủ")
            result=execute(json.loads(raw.decode("utf-8"),parse_constant=lambda _c:(_ for _ in ()).throw(ValueError("Invalid JSON constant"))))
        except (ValueError,TypeError):status=400;result={"error":"Dữ liệu không hợp lệ. Kiểm tra chủ đề và tài liệu nguồn."}
        except Exception:status=500;result={"error":"Quy trình chưa hoàn tất."}
        body=json.dumps(result,ensure_ascii=False).encode("utf-8");self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
