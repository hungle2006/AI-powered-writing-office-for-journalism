from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from editorial import execute
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**k):super().__init__(*a,directory="public",**k)
    def do_POST(self):
        if self.path!="/api/editorial":self.send_error(404);return
        try:
            data=execute(json.loads(self.rfile.read(int(self.headers["Content-Length"]))));status=200
        except Exception:status=400;data={"error":"Invalid request"}
        b=json.dumps(data).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
