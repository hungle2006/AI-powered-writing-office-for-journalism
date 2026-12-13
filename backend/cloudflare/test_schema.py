import sqlite3,pathlib
db=sqlite3.connect(':memory:')
db.execute('PRAGMA foreign_keys=ON')
db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text())
db.execute("insert into users(id,email,password_hash) values('a','a@example.invalid','test'),('b','b@example.invalid','test')")
db.execute("insert into projects(id,owner_id,payload) values('p','a','{}')")
baseline = db.execute("SELECT id, owner_id, payload, revision FROM projects").fetchall()
for _ in range(2):
    for name in ('migration-ai-ledger.sql', 'migration-devices.sql', 'migration-ai-tasks.sql', 'migration-ai-reviews.sql',
                 'migration-ai-workflows.sql', 'migration-workflow-runtime.sql', 'migration-workflow-background.sql',
                 'migration-workflow-background-model.sql', 'migration-ai-provider-admission.sql', 'migration-research-runner-claims.sql'):
        db.executescript(pathlib.Path(__file__).with_name(name).read_text())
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
db.execute("delete from projects where id='p' and owner_id='a'")
assert db.execute("select count(*) from revisions").fetchone()[0]==0
print('SQLite trigger, owner predicate, stale revision, cascade and additive migration reapplication PASS')
