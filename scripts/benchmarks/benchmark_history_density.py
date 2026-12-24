#!/usr/bin/env python3
"""Offline synthetic SQL benchmark. Read-only repo; SQLite in-memory only."""
import pathlib, re, sqlite3, time, statistics, random, argparse
p=argparse.ArgumentParser()
p.add_argument('repo',nargs='?',default=str(pathlib.Path(__file__).resolve().parents[2]))
p.add_argument('--iterations',type=int,default=9)
p.add_argument('--sizes',type=int,nargs='+',default=[1000,10000,30000])
p.add_argument('--ties',type=int,nargs='+',default=[1,3,100])
args=p.parse_args()
m=pathlib.Path(args.repo)/'backend/cloudflare'
sql=re.search(r'if\(d.action===\'ai_task_list\'\)\{\s*const rows=await q\("([^"]+)"', (m/'ai-quota.mjs').read_text(encoding="utf-8"))[1]
forced=sql.replace('FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id)', 'FROM ai_request_ledger l CROSS JOIN ai_task_records t USING(owner_id,request_id)').replace('WHERE t.owner_id=?','WHERE l.owner_id=?')
postlimit="""SELECT t.request_id,t.role,t.title,t.status,t.created_at,t.finished_at,r.decision AS review_decision FROM ("""+sql.replace('r.decision AS review_decision','t.owner_id').replace(' LEFT JOIN ai_task_reviews r ON r.owner_id=t.owner_id AND r.request_id=t.request_id','')+""") t LEFT JOIN ai_task_reviews r ON r.owner_id=t.owner_id AND r.request_id=t.request_id ORDER BY t.created_at DESC,t.request_id DESC"""
assert forced != sql and 'CROSS JOIN' in forced, 'History query changed: review benchmark variants before running'
variants={'original':sql,'ledger-first':forced,'postlimit-review':postlimit}
def sample(n,k,kind):
    if kind=='old': return list(range(k))
    if kind=='recent': return list(range(n-k,n))
    return sorted(random.Random(n+k).sample(range(n),k))
def fixture(n,ties,frac,kind,analyze):
    c=sqlite3.connect(':memory:')
    c.execute('PRAGMA foreign_keys=ON')
    for fname in ['migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql']:
        c.executescript((m/fname).read_text(encoding="utf-8"))
    k=max(1,round(n*frac))
    for owner in ['A','B']:
        # deterministic but nonchronological IDs; equal time groups expose missing tie-breaks
        ids=list(range(n));random.Random(2026).shuffle(ids)
        uid=lambda i:f'{ids[i]:032x}'
        c.executemany('INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,?,?)', ((owner,uid(i),'f','l',i//ties,2,'completed') for i in range(n)))
        chosen=sample(n,k,kind)
        c.executemany('INSERT INTO ai_task_records VALUES(?,?,?,?,?,?,?,?)', ((owner,uid(i),'eva','x'+str(i)*100,'draft','p','m',i//ties) for i in chosen))
        c.executemany('INSERT INTO ai_task_reviews VALUES(?,?,?,?,?)', ((owner,uid(i),'f'*64,['approved','rejected','revision_requested'][i%3],i//ties) for i in chosen[::2]))
    if analyze:c.execute('ANALYZE')
    return c,k
print('sqlite',sqlite3.sqlite_version,'iters',args.iterations,flush=True)
print('n,ties,saved,shape,analyze,rows,original_ms,ledger_first_ms,postlimit_review_ms,forced_ratio,post_ratio',flush=True)
plans={}
wins={x:[] for x in ('ledger-first','postlimit-review')}
for n in args.sizes:
 for ties in args.ties:
  for frac,kind in [(0.001,'old'),(0.01,'old'),(0.01,'recent'),(0.01,'uniform'),(0.1,'uniform'),(2/3,'uniform'),(1,'uniform')]:
   # test planner with/without stats
   for analyze in (False,True):
    c,k=fixture(n,ties,frac,kind,analyze)
    expected=c.execute(sql,('A',)).fetchall()
    for name,q in variants.items():
       assert c.execute(q,('A',)).fetchall()==expected,(n,ties,k,kind,analyze,name)
       plan=tuple(r[-1] for r in c.execute('EXPLAIN QUERY PLAN '+q,('A',)))
       plans.setdefault((name,plan),(n,ties,k,kind,analyze))
    times={name:[] for name in variants}
    for i in range(args.iterations):
       order=list(variants);random.Random(i).shuffle(order)
       for name in order:
          t=time.perf_counter_ns(); rows=c.execute(variants[name],('A',)).fetchall(); times[name].append((time.perf_counter_ns()-t)/1e6)
    a,b,d=[statistics.median(times[name]) for name in variants]
    print(f'{n},{ties},{k},{kind},{int(analyze)},{len(expected)},{a:.6f},{b:.6f},{d:.6f},{b/a:.3f},{d/a:.3f}',flush=True)
    for name,v in [('ledger-first',b/a),('postlimit-review',d/a)]:wins[name].append((v,n,ties,k,kind,analyze))
    c.close()
for (name,plan),example in plans.items():print('PLAN',name,example,*plan,sep='\n',flush=True)
for name,vals in wins.items():
 print('SUMMARY',name,len(vals),'min',min(vals),'max',max(vals),'wins < 0.95',sum(x[0]<.95 for x in vals),'regressions > 1.05',sum(x[0]>1.05 for x in vals),flush=True)
