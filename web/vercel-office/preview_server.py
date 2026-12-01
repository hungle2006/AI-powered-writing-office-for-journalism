"""Local editorial QA server; production continues to use the existing APIs."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os, json, argparse
from editorial import execute

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(Path(__file__).parent/'public'),**kwargs)
    def do_POST(self):
        if self.path!='/api/editorial':self.send_error(404);return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=250000:raise ValueError('Invalid input size')
            data=execute(json.loads(self.rfile.read(length)));status=200
        except Exception:
            status=400;data={'error':'Invalid request'}
        body=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=int(os.environ.get('PORT','8765')))
    parser.add_argument('--host',default='127.0.0.1')
    options,_=parser.parse_known_args()
    print(f'Preview listening on http://{options.host}:{options.port}',flush=True)
    ThreadingHTTPServer((options.host,options.port),Handler).serve_forever()
