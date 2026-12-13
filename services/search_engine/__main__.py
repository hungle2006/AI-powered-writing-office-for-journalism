"""Operator CLI; no server or network listener."""
import argparse
import json
from .engine import Engine
from .tools import prepare_research
from .retrieval import prepare as prepare_retrieval, execute as execute_retrieval
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description="Independent Office Search")
    p.add_argument("--db",required=True,help="Private operator-owned SQLite path")
    s=p.add_subparsers(dest="command",required=True)
    a=s.add_parser("seed");a.add_argument("urls",nargs="+")
    a=s.add_parser("crawl");a.add_argument("--limit",type=int,default=20);a.add_argument("--depth",type=int,default=2)
    for name in ("search","research"):
        a=s.add_parser(name);a.add_argument("query");a.add_argument("--limit",type=int,default=5)
    a=s.add_parser("refresh");a.add_argument("url")
    s.add_parser("status")
    a=s.add_parser("retrieval-prepare");a.add_argument("targets",type=Path)
    a=s.add_parser("retrieval-run");a.add_argument("preview",type=Path);a.add_argument("--approve",required=True)
    args=p.parse_args()
    def read_json(path):
        with path.open("rb") as stream:
            raw=stream.read(32769)
        if len(raw)>32768:
            raise ValueError("Retrieval plan too large")
        return json.loads(raw)
    if args.command=="retrieval-prepare":
        print(json.dumps(prepare_retrieval(read_json(args.targets)),ensure_ascii=False,indent=2))
        return
    e=Engine(args.db)
    try:
        if args.command=="seed":result={"added":sum(e.enqueue(u) for u in args.urls)}
        elif args.command=="crawl":result=e.crawl(args.limit,args.depth)
        elif args.command=="search":result=e.search(args.query,args.limit)
        elif args.command=="research":result=prepare_research(e,args.query,args.limit)
        elif args.command=="refresh":result={"queued":e.refresh(args.url)}
        elif args.command=="retrieval-run":result=execute_retrieval(e,read_json(args.preview),args.approve)
        else:result=e.status()
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        e.close()

if __name__=="__main__":
    main()
