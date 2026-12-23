"""Durable bounded public corpus, discovery, FTS5 retrieval and source snapshots."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import math
import re
import sqlite3
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, quote, unquote
from urllib.robotparser import RobotFileParser
from xml.etree.ElementTree import ParseError
from .fetch import canonical, fetch, FetchError, UA
from .extract import extract

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def normalize(text):
    if text.isascii():
        return text.lower()
    return "".join(c for c in unicodedata.normalize("NFD",text.lower().replace("đ","d")) if not unicodedata.combining(c))

def terms(query):
    if not isinstance(query,str) or not 1<=len(query)<=300:
        raise ValueError("Query must be 1–300 characters")
    return list(dict.fromkeys(re.findall(r"[^\W_]+",normalize(query),re.UNICODE)))[:24]

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def robots_path(value):
    if not value:
        return "/"
    return quote(value, safe="/?#[]@!$&'()*+,;=:%-._~") or "/"

class Robots(RobotFileParser):
    """Stdlib parser plus RFC 9309 groups: exact product token (else "*"), merged groups, longest match.

    Older stdlib parsers use substring agents, the first "*" group and first-match rules;
    a URL must pass both decisions, so neither can loosen robots.txt."""
    def parse(self,lines):
        lines=list(lines)
        self.rfc_groups=[]
        group=None
        for line in lines:
            key,sep,value=line.split("#",1)[0].partition(":")
            key,value=key.strip().lower(),value.strip()
            if not sep:
                continue
            if key=="user-agent":
                if group is None or group["closed"]:
                    group={"agents":set(),"rules":[],"delay":None,"closed":False}
                    self.rfc_groups.append(group)
                group["agents"].add(value.lower())
            elif group is not None and key in ("allow","disallow","crawl-delay","request-rate"):
                group["closed"]=True
                if key in ("allow","disallow") and value:
                    group["rules"].append((robots_path(value),key=="allow"))
                elif key=="crawl-delay":
                    # The stdlib keeps only integer delays; a fractional one must not fall back to 1 s.
                    try:
                        delay=float(value)
                    except ValueError:
                        continue
                    if math.isfinite(delay) and delay>=0:
                        group["delay"]=delay
        super().parse(lines)
    def _rfc_groups(self,useragent):
        token=useragent.split("/")[0].strip().lower()
        groups=getattr(self,"rfc_groups",[])
        return [g for g in groups if token in g["agents"]] or [g for g in groups if "*" in g["agents"]]
    def can_fetch(self,useragent,url):
        if not super().can_fetch(useragent,url):
            return False
        p=urlsplit(url)
        target=robots_path(urlunsplit(("","",p.path,p.query,"")))
        if target=="/robots.txt":
            return True
        matches=[(len(path),allow) for g in self._rfc_groups(useragent) for path,allow in g["rules"] if target.startswith(path)]
        # Longest rule wins; on an equal-length tie the least restrictive (allow) rule wins.
        return not matches or max(matches)[1]
    def crawl_delay(self,useragent):
        delays=[d for d in (super().crawl_delay(useragent),*(g["delay"] for g in self._rfc_groups(useragent))) if d is not None]
        return max(delays) if delays else None

class Engine:
    def __init__(self,path,readonly=False):
        self.path = None if str(path)==":memory:" else Path(path).resolve()
        self.db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=10) if readonly else sqlite3.connect(path,timeout=10)
        self.db.row_factory=sqlite3.Row
        if readonly:
            self.db.execute('PRAGMA query_only=ON')
            return
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS frontier(url TEXT PRIMARY KEY, depth INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending', reason TEXT, updated REAL);
        CREATE INDEX IF NOT EXISTS idx_frontier_pending ON frontier(state, depth, url);
        CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY,url TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,body_sha256 TEXT NOT NULL,raw_sha256 TEXT NOT NULL,fetched_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_snapshots_url ON snapshots(url);
        CREATE TABLE IF NOT EXISTS current_pages(url TEXT PRIMARY KEY,snapshot_id TEXT NOT NULL);
        CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(url UNINDEXED,snapshot_id UNINDEXED,title,body,tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE IF NOT EXISTS host_access(host TEXT PRIMARY KEY,last_access REAL NOT NULL);
        """)
        self.db.commit()
    def close(self):
        self.db.close()
    def enqueue(self,url,depth=0):
        url=canonical(url)
        if type(depth)is not int or not 0<=depth<=5:
            raise ValueError("Depth must be 0–5")
        with self.db:
            if self.db.execute("SELECT count(*) FROM frontier").fetchone()[0]>=100000:
                return False
            return self.db.execute("INSERT OR IGNORE INTO frontier(url,depth) VALUES(?,?)",(url,depth)).rowcount==1
    def _pace(self,host,delay,sleep,clock):
        # Single crawler process per database. Persistent spacing across invocations.
        row=self.db.execute("SELECT last_access FROM host_access WHERE host=?",(host,)).fetchone()
        if row:
            sleep(max(0,delay-(clock()-row[0])))
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO host_access VALUES(?,?)",(host,clock()))
    def _robots(self,url,transport,sleep,clock,cache,*,discover_sitemaps=True):
        p=urlsplit(url)
        root="https://"+p.hostname
        if root not in cache:
            self._pace(p.hostname,1,sleep,clock)
            status,_,raw,*_=transport(root+"/robots.txt")
            robot=Robots()
            robot.set_url(root+"/robots.txt")
            if status in (404,410):
                robot.parse(["User-agent: *","Disallow:"])
            elif status==200:
                rules=raw.decode("utf-8-sig",errors="replace").splitlines()
                # robotparser cannot reliably interpret all wildcard rules; fail closed.
                if any(re.match(r"\s*(?:allow|disallow)\s*:",line,re.I) and any(c in line.split("#",1)[0].split(":",1)[1] for c in ("*","$")) for line in rules):
                    raise FetchError("Complex robots rules require review","robots_complex")
                robot.parse(rules)
            else:
                raise FetchError("Robots unavailable or denied",f"robots_http_{status}")
            cache[root]=robot
            for sitemap in (robot.site_maps() or [])[:10] if discover_sitemaps else []:
                try:
                    if urlsplit(canonical(sitemap)).hostname==p.hostname:
                        self.enqueue(sitemap,1)
                except ValueError:
                    pass
        return cache[root]
    def _save(self,url,title,body,raw):
        body_hash=sha(body.encode())
        raw_hash=sha(raw)
        snapshot_id=sha((url+"\n"+raw_hash+"\n"+body_hash+"\n"+title).encode())
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?,?,?,?,?)",(snapshot_id,url,title,body,body_hash,raw_hash,now_iso()))
            self.db.execute("DELETE FROM pages_fts WHERE url=?",(url,))
            self.db.execute("INSERT INTO pages_fts VALUES(?,?,?,?)",(url,snapshot_id,normalize(title),normalize(body)))
            self.db.execute("INSERT OR REPLACE INTO current_pages VALUES(?,?)",(url,snapshot_id))
        return snapshot_id
    @contextmanager
    def _crawl_lock(self):
        """A local sidecar transaction releases automatically on exit or process death."""
        if self.path is None:
            yield
            return
        lock = sqlite3.connect(self.path.with_name(self.path.name+".crawl-lock"), timeout=0)
        try:
            try:
                lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as exc:
                if getattr(exc,"sqlite_errorcode",None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    raise ValueError("Another crawler is active for this index") from exc
                raise
            yield
        finally:
            lock.close()
    def crawl(self,limit=20,max_depth=2,*,transport=fetch,sleep=time.sleep,clock=time.time):
        with self._crawl_lock():
            return self._crawl(limit,max_depth,transport,sleep,clock)
    def _crawl(self,limit,max_depth,transport,sleep,clock):
        if type(limit)is not int or not 1<=limit<=100 or type(max_depth)is not int or not 0<=max_depth<=5:
            raise ValueError("Crawl budget out of range")
        robots={}
        stats={"attempted":0,"indexed":0,"denied":0,"errors":0,"discovered":0}
        blocked_hosts=set()
        failures={}
        for _ in range(limit):
            row=self.db.execute("SELECT url,depth FROM frontier WHERE state='pending' AND depth<=? ORDER BY depth,url LIMIT 1",(max_depth,)).fetchone()
            if not row:
                break
            url,depth=row
            host=urlsplit(url).hostname
            stats["attempted"]+=1
            state,reason="denied","robots"
            try:
                if host in blocked_hosts:
                    raise FetchError("Host paused","host_paused")
                robot=self._robots(url,transport,sleep,clock,robots)
                delay=max(1,robot.crawl_delay(UA) or 1)
                rate=robot.request_rate(UA)
                if rate and rate.requests:
                    delay=max(delay,rate.seconds/rate.requests)
                if delay>60 or not robot.can_fetch(UA,url):
                    stats["denied"]+=1
                else:
                    self._pace(host,delay,sleep,clock)
                    status,media,raw,*headers=transport(url)
                    if status==429:
                        blocked_hosts.add(host)
                    if status!=200:
                        raise FetchError("HTTP "+str(status),f"http_{status}")
                    title,body,links,noindex=extract(url,media,raw,headers[1] if len(headers)>1 else None)
                    directives=set(re.findall(r"[a-z]+",str(headers[0]).lower())) if headers else set()
                    noindex=noindex or bool(directives & {"noindex","none"})
                    if directives & {"nofollow","none"}:
                        links=[]
                    if body and not noindex:
                        self._save(url,title,body,raw)
                        stats["indexed"]+=1
                    elif noindex:
                        with self.db:
                            self.db.execute("DELETE FROM pages_fts WHERE url=?",(url,))
                            self.db.execute("DELETE FROM current_pages WHERE url=?",(url,))
                    if depth<max_depth:
                        for link in links:
                            try:
                                # Stay within the seed domain. Other domains require explicit seeds.
                                if urlsplit(canonical(link)).hostname==host:
                                    stats["discovered"]+=int(self.enqueue(link,depth+1))
                            except ValueError:
                                pass
                    state,reason="done","noindex" if noindex else "ok"
            except (ValueError,OSError,RuntimeError,ParseError) as exc:
                state,reason="error",exc.code if isinstance(exc,FetchError) else type(exc).__name__
                if reason=="robots_http_429":
                    blocked_hosts.add(host)
                failures[reason]=failures.get(reason,0)+1
                stats["errors"]+=1
            with self.db:
                self.db.execute("UPDATE frontier SET state=?,reason=?,updated=? WHERE url=?",(state,reason,clock(),url))
        return {**stats,"error_reasons":failures}
    def search(self,query,limit=10):
        if type(limit)is not int or not 1<=limit<=20:
            raise ValueError("Result limit 1–20")
        ts=terms(query)
        if not ts:
            return []
        match=" OR ".join('"'+t+'"' for t in ts)
        rows=self.db.execute("""SELECT s.*,bm25(pages_fts,0,0,4,1) AS score FROM pages_fts JOIN snapshots s ON s.id=pages_fts.snapshot_id WHERE pages_fts MATCH ? ORDER BY score,s.url LIMIT ?""",(match,limit)).fetchall()
        def excerpt_score(pair):
            normalized=normalize(pair[1])
            return sum(t in normalized for t in ts)
        result=[]
        for r in rows:
            # Normalize each chunk once; retain original text, offsets, and first-match ties.
            chunks=((m.start(),m.group()) for m in re.finditer(r"[^\n]{1,800}",r["body"]))
            offset,excerpt=max(chunks,key=excerpt_score,default=(0,""))
            result.append({"id":r["id"],"url":r["url"],"title":r["title"],"excerpt":excerpt,"offset":offset,"body_sha256":r["body_sha256"],"raw_sha256":r["raw_sha256"],"fetched_at":r["fetched_at"],"verification":"retrieved_not_fact_verified"})
        return result
    def read(self,snapshot_id,offset=0,length=1200):
        if not isinstance(snapshot_id,str) or not re.fullmatch("[a-f0-9]{64}",snapshot_id) or type(offset)is not int or offset<0 or type(length)is not int or not 1<=length<=4000:
            raise ValueError("Invalid snapshot range")
        r=self.db.execute("SELECT * FROM snapshots WHERE id=?",(snapshot_id,)).fetchone()
        if not r or not self.db.execute("SELECT 1 FROM current_pages WHERE url=?",(r["url"],)).fetchone():
            raise ValueError("Source unavailable")
        if sha(r["body"].encode())!=r["body_sha256"]:
            raise ValueError("Snapshot digest mismatch")
        return {"id":r["id"],"url":r["url"],"title":r["title"],"excerpt":r["body"][offset:offset+length],"offset":offset,"body_sha256":r["body_sha256"],"raw_sha256":r["raw_sha256"],"fetched_at":r["fetched_at"],"verification":"retrieved_not_fact_verified"}
    def refresh(self,url):
        with self.db:
            return self.db.execute("UPDATE frontier SET state='pending',reason=NULL WHERE url=?",(canonical(url),)).rowcount==1
    def status(self):
        return {"pages":self.db.execute("SELECT count(*) FROM current_pages").fetchone()[0],"frontier":dict(self.db.execute("SELECT state,count(*) FROM frontier GROUP BY state").fetchall()),"scope":"seeded public HTTPS corpus; not whole Internet"}
