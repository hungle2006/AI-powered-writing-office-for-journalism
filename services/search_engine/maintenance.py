"""Operator-only SQLite backup and retention commands; never exposed over HTTP."""
import argparse
import os
from pathlib import Path
import sqlite3
from .engine import Engine
from .fetch import canonical

def backup(database,destination):
    source=Path(database).resolve()
    target=Path(destination).resolve()
    if source==target or not source.is_file() or target.exists():
        raise ValueError("Use a new backup file")
    fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    src=dst=None
    try:
        src=sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)
        dst=sqlite3.connect(target)
        src.backup(dst)
        if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise RuntimeError("Backup integrity failure")
    except BaseException:
        if dst is not None:dst.close();dst=None
        target.unlink(missing_ok=True)
        raise
    finally:
        if src is not None:src.close()
        if dst is not None:dst.close()

def purge(database,url):
    url=canonical(url)
    e=Engine(database)
    try:
        with e._crawl_lock(),e.db:
            e.db.execute("DELETE FROM pages_fts WHERE url=?",(url,))
            e.db.execute("DELETE FROM current_pages WHERE url=?",(url,))
            e.db.execute("DELETE FROM snapshots WHERE url=?",(url,))
            # Keep a tombstone to prevent rediscovery by INSERT OR IGNORE.
            e.db.execute("INSERT INTO frontier(url,depth,state,reason) VALUES(?,0,'denied','operator_removed') ON CONFLICT(url) DO UPDATE SET state='denied',reason='operator_removed'",(url,))
    finally:e.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    s=p.add_subparsers(dest="command",required=True)
    b=s.add_parser("backup");b.add_argument("destination")
    r=s.add_parser("purge");r.add_argument("url")
    a=p.parse_args()
    if a.command=="backup":backup(a.db,a.destination)
    else:purge(a.db,a.url)

if __name__=="__main__":main()
