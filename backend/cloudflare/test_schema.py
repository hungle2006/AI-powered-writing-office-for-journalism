import sqlite3,pathlib
db=sqlite3.connect(':memory:')
db.execute('PRAGMA foreign_keys=ON')
db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text())
db.execute("insert into users(id,email,password_hash) values('a','a@example.invalid','test'),('b','b@example.invalid','test')")
db.execute("insert into projects(id,owner_id,payload) values('p','a','{}')")
assert db.execute("select count(*) from revisions").fetchone()[0]==1
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','b',1)).rowcount==0
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','a',1)).rowcount==1
assert db.execute("update projects set revision=revision+1 where id=? and owner_id=? and revision=?",('p','a',1)).rowcount==0
assert db.execute("select count(*) from revisions").fetchone()[0]==2
db.execute("delete from projects where id='p' and owner_id='a'")
assert db.execute("select count(*) from revisions").fetchone()[0]==0
print('SQLite trigger, owner predicate, stale revision and cascade PASS')
