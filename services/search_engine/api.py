"""Loopback-only authenticated read-only tool API, intended for local embedding.

Do not expose this HTTP listener to the Internet. Deploy behind a separately
reviewed TLS/private-network gateway if remote access is needed.
"""
import argparse
import hmac
import json
import os
import re
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .engine import Engine
from .tools import execute,TOOLS,prepare_research

MAX_REQUEST=8192

def strict_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate key")
        result[key]=value
    return result

def invalid_constant(_value):
    raise ValueError("Invalid JSON constant")

def make_server(database,token,port=8765,*,container_bind=False):
    if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token):
        raise ValueError("Set a strong OFFICE_SEARCH_TOKEN (32–128 URL-safe characters)")
    if type(port)is not int or not 0<=port<=65535:
        raise ValueError("Invalid port")
    database=os.path.abspath(database)
    # Fail early if there is no initialized index.
    e=Engine(database,readonly=True)
    e.close()
    recent=deque()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)
        def log_message(self,*args):
            pass  # Never log queries, source excerpts or token.
        def reply(self,status,value):
            data=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
            self.send_response(status)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Connection","close")
            self.end_headers()
            self.wfile.write(data)
            self.close_connection=True
        def authorized(self):
            if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}":
                self.reply(403,{"error":"Invalid host"})
                return False
            auth=self.headers.get("Authorization","")
            if not auth.isascii() or not hmac.compare_digest(auth,"Bearer "+token):
                self.reply(401,{"error":"Unauthorized"})
                return False
            if self.headers.get("Origin") or self.headers.get("Transfer-Encoding"):
                self.reply(403,{"error":"Browser origins and transfer encoding unsupported"})
                return False
            now=time.monotonic()
            while recent and recent[0]<=now-60:recent.popleft()
            if len(recent)>=60:
                self.reply(429,{"error":"Rate limit"})
                return False
            recent.append(now)
            return True
        def do_GET(self):
            if not self.authorized():return
            if self.path=="/v1/tools":
                self.reply(200,{"tools":TOOLS})
            elif self.path=="/v1/status":
                with_engine(self,lambda engine:engine.status())
            else:self.reply(404,{"error":"Unknown route"})
        def do_POST(self):
            if not self.authorized():return
            if self.path not in ("/v1/tools/execute","/v1/research"):
                self.reply(404,{"error":"Unknown route"});return
            if self.headers.get_content_type()!="application/json":
                self.reply(415,{"error":"JSON required"});return
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,5}",lengths[0]) or not 1<=int(lengths[0])<=MAX_REQUEST:
                self.reply(413,{"error":"Request too large or missing"});return
            try:
                length=int(lengths[0])
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError()
                value=json.loads(raw,object_pairs_hook=strict_pairs,parse_constant=invalid_constant)
                if not isinstance(value,dict):raise ValueError()
                if self.path=="/v1/tools/execute":
                    if set(value)!={"name","args"}:raise ValueError()
                    action=lambda engine:execute(engine,value["name"],value["args"])
                else:
                    if not {"query"}<=value.keys()<={"query","limit"}:raise ValueError()
                    action=lambda engine:prepare_research(engine,value["query"],value.get("limit",5))
            except (ValueError,TypeError,RecursionError,OSError):
                self.reply(400,{"error":"Invalid request"});return
            with_engine(self,action)
    def with_engine(handler,action):
        e=None
        try:
            e=Engine(database,readonly=True)
            result=action(e)
        except (ValueError,TypeError,RecursionError):
            handler.reply(400,{"error":"Invalid tool arguments or unavailable source"});return
        except Exception:
            handler.reply(503,{"error":"Search index unavailable"});return
        finally:
            if e is not None:e.close()
        handler.reply(200,result)
    return ThreadingHTTPServer(("0.0.0.0" if container_bind else "127.0.0.1",port),Handler)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    server=make_server(a.db,os.environ.get("OFFICE_SEARCH_TOKEN"),a.port)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=="__main__":main()
