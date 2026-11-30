from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fixture_workflow import execute
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        status=200
        try:
            origin=self.headers.get("Origin")
            host=self.headers.get("Host","")
            if origin and origin!="https://"+host:raise ValueError("Origin not allowed")
            if self.headers.get_content_type()!="application/json":raise ValueError("JSON required")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=1024:raise ValueError("Invalid body")
            body=json.loads(self.rfile.read(n))
            if not isinstance(body,dict):raise ValueError("Invalid JSON")
            if set(body)!={"approved"} or type(body["approved"]) is not bool:raise ValueError("Boolean approval required")
            result=execute(body["approved"])
        except (ValueError,TypeError):status=400;result={"error":"Invalid demo request"}
        except Exception:status=500;result={"error":"Fixture workflow failed"}
        payload=json.dumps(result).encode("utf-8");self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
