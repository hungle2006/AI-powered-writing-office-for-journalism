"""Local-only preview with actual existing LangGraph fixture and explicit approval."""
import argparse,json,os,threading,tempfile,uuid
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from office_graph import build_graph
os.environ["OFFICE_PROVIDER"]="fixture"
class Workflow:
    def __init__(self,directory):
        self.dir=Path(directory);self.dir.mkdir(parents=True,exist_ok=True)
        self.db=str(self.dir/"checkpoint.sqlite");self.config=None;self.lock=threading.Lock()
    def run(self):
        with self.lock:
            if self.config:raise ValueError("Approve or reject the current draft first")
            thread=uuid.uuid4().hex;data=self.dir/(thread+".csv");data.write_text("value\n2\n4\n6\n", encoding="utf-8")
            cfg={"configurable":{"thread_id":thread}}
            with SqliteSaver.from_conn_string(self.db) as saver:
                graph=build_graph(saver);events=[]
                for event in graph.stream({"csv_path":str(data),"retries":0},cfg,stream_mode="updates"):events+=list(event.keys())
                state=graph.get_state(cfg)
                if state.next!=("approval",):raise RuntimeError("Fixture did not reach approval")
                self.config=cfg
                return {"mode":"fixture","status":"awaiting_approval","events":events,"draft":state.values["draft"],"facts":state.values["verified_facts"]}
    def approve(self,value):
        with self.lock:
            if type(value) is not bool or self.config is None:raise ValueError("No pending draft or invalid approval")
            with SqliteSaver.from_conn_string(self.db) as saver:result=build_graph(saver).invoke(Command(resume=value),self.config)
            self.config=None
            return {"mode":"fixture","status":result["status"],"draft":result["draft"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--web",required=True);p.add_argument("--port",type=int,default=8765);args=p.parse_args()
    web=Path(args.web).resolve()
    with tempfile.TemporaryDirectory(prefix="office-preview-") as d:
        flow=Workflow(d)
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self,*a,**kw):super().__init__(*a,directory=str(web),**kw)
            def do_POST(self):
                status=200
                try:
                    # Prevent cross-origin requests to local service.
                    origin=self.headers.get("Origin")
                    if origin not in (None,f"http://127.0.0.1:{args.port}",f"http://localhost:{args.port}"):raise ValueError("Origin not allowed")
                    if self.headers.get_content_type()!="application/json":raise ValueError("JSON required")
                    n=int(self.headers.get("Content-Length",0))
                    if not 0<n<=1024:raise ValueError("Invalid body")
                    data=json.loads(self.rfile.read(n))
                    if self.path=="/api/run":result=flow.run()
                    elif self.path=="/api/approval":result=flow.approve(data.get("approved"))
                    else:status=404;result={"error":"Unknown route"}
                except ValueError as e:status=400;result={"error":str(e)}
                except Exception:status=500;result={"error":"Workflow failed; inspect server log"}
                payload=json.dumps(result).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
        print(f"Local preview: http://127.0.0.1:{args.port}",flush=True)
        ThreadingHTTPServer(("127.0.0.1",args.port),Handler).serve_forever()
if __name__=="__main__":main()
