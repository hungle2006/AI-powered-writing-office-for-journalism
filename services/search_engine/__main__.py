"""Operator CLI; no server or network listener."""
import argparse
import json
from .engine import Engine
from .tools import prepare_research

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
    args=p.parse_args()
    e=Engine(args.db)
    try:
        if args.command=="seed":result={"added":sum(e.enqueue(u) for u in args.urls)}
        elif args.command=="crawl":result=e.crawl(args.limit,args.depth)
        elif args.command=="search":result=e.search(args.query,args.limit)
        elif args.command=="research":result=prepare_research(e,args.query,args.limit)
        elif args.command=="refresh":result={"queued":e.refresh(args.url)}
        else:result=e.status()
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        e.close()

if __name__=="__main__":
    main()
