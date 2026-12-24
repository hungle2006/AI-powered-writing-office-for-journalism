import sqlite3,pathlib
db=sqlite3.connect(':memory:')
# D1 deliberately sets a lower compound SELECT limit than stock SQLite.
db.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT,5)
db.execute('PRAGMA foreign_keys=ON')
db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text(encoding="utf-8"))
db.execute("insert into users(id,email,password_hash) values('a','a@example.invalid','test'),('b','b@example.invalid','test')")
db.execute("insert into projects(id,owner_id,payload) values('p','a','{}')")
baseline = db.execute("SELECT id, owner_id, payload, revision FROM projects").fetchall()
for _ in range(2):
    for name in ('migration-ai-ledger.sql', 'migration-devices.sql', 'migration-ai-tasks.sql', 'migration-ai-reviews.sql',
                 'migration-ai-workflows.sql', 'migration-workflow-runtime.sql', 'migration-workflow-background.sql',
                 'migration-agent-skills.sql', 'migration-runtime-events.sql', 'migration-workflow-background-model.sql', 'migration-ai-provider-admission.sql', 'migration-research-runner-claims.sql',
                 'migration-research-runner-checkpoints.sql', 'migration-research-runner-cancel-intents.sql', 'migration-perf-indexes-20261224.sql'):
        db.executescript(pathlib.Path(__file__).with_name(name).read_text(encoding="utf-8"))
assert db.execute("SELECT id, owner_id, payload, revision FROM projects").fetchall() == baseline
assert db.execute("PRAGMA integrity_check").fetchall() == [('ok',)]
assert db.execute("PRAGMA foreign_key_check").fetchall() == []
assert db.execute("SELECT COUNT(*) FROM ai_request_ledger").fetchone() == (0,)
assert db.execute("SELECT COUNT(*) FROM hybrid_devices").fetchone() == (0,)
assert db.execute("select count(*) from revisions").fetchone()[0]==1
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','b',1)).rowcount==0
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','a',1)).rowcount==1
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','a',1)).rowcount==0
assert db.execute("select count(*) from revisions").fetchone()[0]==2
# Journal changes and checkpoint changes have the same rollback boundary.
db.execute("INSERT INTO ai_workflows(owner_id,workflow_id,goal,plan_json,created_at) VALUES('a','w','fixture','{}',100)")
db.execute("INSERT INTO ai_workflow_runtime_jobs(owner_id,workflow_id,project_id,project_revision,project_sha256,updated_at) VALUES('a','w','p',1,'fixture',100)")
db.execute("INSERT INTO ai_workflow_runtime_nodes(owner_id,workflow_id,task_id,request_id,role,kind,tool,deps_json,input_json,state,updated_at) VALUES('a','w','t','r','leo','tool','statistics','[]','{}','queued',100)")
count = db.execute("SELECT COUNT(*) FROM office_runtime_events").fetchone()[0]
db.execute('SAVEPOINT journal_fault')
db.execute("UPDATE ai_workflow_runtime_nodes SET version=version+1,state='computing',attempts=1,prepared_sha256='fixture',updated_at=101 WHERE task_id='t'")
assert db.execute("SELECT COUNT(*) FROM office_runtime_events").fetchone()[0] > count
db.execute('ROLLBACK TO journal_fault');db.execute('RELEASE journal_fault')
assert db.execute("SELECT COUNT(*) FROM office_runtime_events").fetchone()[0] == count
assert db.execute("SELECT state,attempts FROM ai_workflow_runtime_nodes").fetchone() == ('queued',0)
# A duplicate delivery is a no-op, including the retention counter.
row=db.execute("SELECT event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at FROM office_runtime_events LIMIT 1").fetchone()
db.execute("INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?)",row)
assert db.execute("SELECT live_count FROM office_runtime_event_clock WHERE owner_id='a'").fetchone()[0]==count
# Retention is bounded without scanning the complete owner journal on each write.
db.execute("WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM n WHERE x<20001) INSERT INTO office_runtime_events(event_id,owner_id,project_id,kind,timestamp,idempotency_key,payload,expires_at) SELECT 'bounded-'||x,'a','p','task.blocked',200,'bounded-'||x,'{}',604999 FROM n")
assert db.execute("SELECT COUNT(*) FROM office_runtime_events WHERE owner_id='a'").fetchone()[0]==20000
assert db.execute("SELECT live_count FROM office_runtime_event_clock WHERE owner_id='a'").fetchone()[0]==20000
print('Atomic journal rollback, idempotency and 20,000-event retention PASS')
db.execute("delete from projects where id='p' and owner_id='a'")
assert db.execute("select count(*) from revisions").fetchone()[0]==0
print('SQLite trigger, owner predicate, stale revision, cascade and additive migration reapplication PASS')

# Checkpoints can represent a lost dispatch response without claiming execution.
attempt = "a" * 64
unknown = ("a", attempt, "b"*64, "c"*40, "d"*64, "unknown", None, 100, 1900)
insert = "INSERT INTO research_runner_checkpoints VALUES(?,?,?,?,?,?,?,?,?)"
for invalid in (
    ("other-owner", *unknown[1:]),
    (*unknown[:1], "not a digest", *unknown[2:]),
    (*unknown[:6], 42, *unknown[7:]),
    (*unknown[:5], "run_known", None, *unknown[7:]),
    (*unknown[:5], "running", 42, *unknown[7:]),
    (*unknown[:8], 1901),
):
    try:
        db.execute(insert, invalid)
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Invalid research checkpoint accepted")
db.execute(insert, unknown)
assert db.execute("SELECT dispatch_state, upstream_run_id FROM research_runner_checkpoints WHERE owner_id=? AND expires_at>?", ("b", 100)).fetchone() is None
assert db.execute("SELECT dispatch_state, upstream_run_id FROM research_runner_checkpoints WHERE owner_id=? AND expires_at>?", ("a", 100)).fetchone() == ("unknown", None)
assert db.execute("SELECT COUNT(*) FROM research_runner_checkpoints WHERE owner_id=? AND expires_at>?", ("a", 1900)).fetchone() == (0,)
finish = """UPDATE research_runner_checkpoints SET dispatch_state='run_known', upstream_run_id=?
WHERE owner_id=? AND attempt_id=? AND dispatch_state='unknown' AND expires_at>?"""
assert db.execute(finish, (42, "a", "e"*64, 101)).rowcount == 0
assert db.execute(finish, (42, "a", attempt, 101)).rowcount == 1
assert db.execute(finish, (43, "a", attempt, 102)).rowcount == 0
assert db.execute("SELECT upstream_run_id FROM research_runner_checkpoints WHERE owner_id='a'").fetchone() == (42,)
assert db.execute("SELECT COUNT(*) FROM research_runner_claims").fetchone() == (0,)
print("Durable research checkpoint schema, expiry, owner predicate and fenced receipt PASS")

# This marker can never outlive deletion of the parent research checkpoint.
for owner, marker in (("b", attempt), ("a", "not-a-digest")):
    try:
        db.execute("INSERT INTO research_runner_cancel_intents VALUES(?,?)", (owner, marker))
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Invalid cancellation marker accepted")
db.execute("INSERT INTO research_runner_cancel_intents VALUES(?,?)", ("a", attempt))
db.execute("DELETE FROM research_runner_checkpoints WHERE owner_id='a'")
assert db.execute("SELECT COUNT(*) FROM research_runner_cancel_intents").fetchone() == (0,)
print("Cancellation marker scope, validation and cascade PASS")
