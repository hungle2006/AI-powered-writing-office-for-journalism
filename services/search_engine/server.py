"""Persistent single-instance service startup and authenticated health probe."""
import argparse
import http.client
import json
import os
from pathlib import Path
from .engine import Engine
from .api import make_server

def check(port):
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
    try:
        conn.request("GET","/v1/status",headers={"Authorization":"Bearer "+os.environ["OFFICE_SEARCH_TOKEN"]})
        response=conn.getresponse()
        data=json.loads(response.read(8192))
        return response.status==200 and type(data.get("pages")) is int
    except (OSError,KeyError,ValueError):
        return False
    finally:
        conn.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default="/data/index.sqlite")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--container-bind",action="store_true")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    if args.check:return 0 if check(args.port) else 1
    # The deployment owns this volume. No index data belongs in the source tree.
    os.umask(0o077)
    path=Path(args.db)
    engine=Engine(path)
    try:
        if engine.db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise RuntimeError("Index integrity check failed")
    finally:
        engine.close()
    server=make_server(path,os.environ.get("OFFICE_SEARCH_TOKEN"),args.port,container_bind=args.container_bind)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
    return 0

if __name__=="__main__":raise SystemExit(main())
