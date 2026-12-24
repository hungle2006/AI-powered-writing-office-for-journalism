"""Local durable DAG primitives. No web listener; default external claims fail closed.

Callers must authenticate before using owner-scoped methods. Lease tokens fence stale
workers; expired external tasks pause for review rather than replay uncertain effects.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import stat
import time
from contextlib import contextmanager
from pathlib import Path

ROLES = frozenset(('atlas', 'sofia', 'leo', 'oliver', 'mia', 'noah', 'eva',
                   'kai', 'emma', 'luna', 'hugo', 'iris'))
STATES = frozenset(('queued', 'running', 'completed', 'paused', 'failed', 'waiting_approval'))


def encoded(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if len(raw.encode()) > 500000:
        raise ValueError('Checkpoint budget exceeded')
    return raw


def identifier(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or not all(
            c.isascii() and (c.isalnum() or c in '._-') for c in value):
        raise ValueError('Invalid identifier')
    return value


def validate_dag(tasks):
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 64:
        raise ValueError('DAG must have 1..64 tasks')
    clean = []
    for t in tasks:
        if not isinstance(t, dict):
            raise ValueError('Invalid task')
        key = identifier(t.get('id'))
        deps = t.get('deps', [])
        if (t.get('role') not in ROLES or t.get('kind') not in ('code', 'external')
                or not isinstance(deps, list) or len(deps) > 64
                or len(set(map(identifier, deps))) != len(deps)):
            raise ValueError('Invalid role, execution kind, or dependencies')
        payload = t.get('input', {})
        encoded(payload)
        clean.append({'id': key, 'role': t['role'], 'kind': t['kind'], 'deps': sorted(deps), 'input': payload})
    keys = {t['id'] for t in clean}
    if len(keys) != len(clean) or any(not set(t['deps']) <= keys for t in clean):
        raise ValueError('Duplicate or unknown task')
    done = set()
    while len(done) < len(keys):
        ready = {t['id'] for t in clean if set(t['deps']) <= done} - done
        if not ready:
            raise ValueError('Cyclic DAG')
        done |= ready
    return sorted(clean, key=lambda t: t['id'])


class Queue:
    def __init__(self, database, *, clock=time.time):
        self.clock = clock
        # State must live in an application-owned directory, never a shared data folder.
        path = Path(database).absolute()
        if os.name != 'posix':
            raise ValueError('Local durable queue requires the tested POSIX storage policy')
        if any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError('State path cannot contain symlinks')
        parent = path.parent.stat()
        if parent.st_uid != os.getuid() or parent.st_mode & 0o022:
            raise ValueError('State parent must be owned by the current user and not shared writable')
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_uid != os.getuid() or info.st_mode & 0o077):
                raise ValueError('State file must be private, owned, and regular')
        finally:
            os.close(fd)
        self.db = sqlite3.connect(str(path), timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=NORMAL')
        self.db.execute('PRAGMA busy_timeout=10000')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS local_jobs(
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, request_key TEXT NOT NULL,
            fingerprint TEXT NOT NULL, status TEXT NOT NULL, UNIQUE(owner,request_key));
          CREATE TABLE IF NOT EXISTS local_tasks(
            job TEXT NOT NULL REFERENCES local_jobs(id), id TEXT NOT NULL,
            role TEXT NOT NULL, kind TEXT NOT NULL, deps TEXT NOT NULL,
            status TEXT NOT NULL, lease TEXT, expires REAL, attempts INTEGER NOT NULL DEFAULT 0,
            checkpoint TEXT NOT NULL DEFAULT '{}', input_json TEXT NOT NULL,
            PRIMARY KEY(job,id));
          CREATE TABLE IF NOT EXISTS local_external_attempts(
            job TEXT NOT NULL, task TEXT NOT NULL, request_id TEXT NOT NULL,
            authorization_sha256 TEXT NOT NULL, status TEXT NOT NULL, started REAL NOT NULL,
            PRIMARY KEY(job,task), FOREIGN KEY(job,task) REFERENCES local_tasks(job,id));
          CREATE TABLE IF NOT EXISTS local_approvals(
            job TEXT PRIMARY KEY REFERENCES local_jobs(id), review_sha256 TEXT NOT NULL,
            approved INTEGER NOT NULL, decided REAL NOT NULL);
          CREATE TABLE IF NOT EXISTS local_agent_memory(
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, project TEXT NOT NULL,
            scope TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
            provenance TEXT NOT NULL, fingerprint TEXT NOT NULL,
            created REAL NOT NULL, expires REAL NOT NULL,
            UNIQUE(owner,project,fingerprint));
          CREATE INDEX IF NOT EXISTS local_memory_scope
            ON local_agent_memory(owner,project,scope,expires);
        ''')

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    @contextmanager
    def transaction(self, *, write=True):
        self.db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def _job(self, owner, job):
        row = self.db.execute('SELECT * FROM local_jobs WHERE id=? AND owner=?',
                              (identifier(job), identifier(owner))).fetchone()
        if row is None:
            raise PermissionError('Job unavailable')
        return row

    def find_request(self, owner, request_key):
        """Look up an existing job without submitting, claiming or resuming it."""
        row = self.db.execute('SELECT id FROM local_jobs WHERE owner=? AND request_key=?',
                              (identifier(owner), identifier(request_key))).fetchone()
        if row is None:
            raise PermissionError('Job unavailable')
        return row['id']

    def submit(self, owner, request_key, tasks):
        identifier(owner)
        identifier(request_key)
        dag = validate_dag(tasks)
        fingerprint = hashlib.sha256(encoded(dag).encode()).hexdigest()
        with self.transaction():
            previous = self.db.execute('SELECT * FROM local_jobs WHERE owner=? AND request_key=?',
                                       (owner, request_key)).fetchone()
            if previous:
                if previous['fingerprint'] != fingerprint:
                    raise ValueError('Idempotency key reused for different DAG')
                return previous['id']
            job = secrets.token_hex(16)
            self.db.execute('INSERT INTO local_jobs VALUES(?,?,?,?,?)',
                            (job, owner, request_key, fingerprint, 'queued'))
            self.db.executemany('INSERT INTO local_tasks(job,id,role,kind,deps,status,input_json) VALUES(?,?,?,?,?,?,?)',
                                [(job, t['id'], t['role'], t['kind'], encoded(t['deps']), 'queued', encoded(t['input'])) for t in dag])
            return job

    def claim(self, owner, job, *, lease_seconds=30):
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 300:
            raise ValueError('Invalid lease duration')
        with self.transaction():
            j = self._job(owner, job)
            if j['status'] not in ('queued', 'running'):
                return None
            now = self.clock()
            expired = self.db.execute('SELECT * FROM local_tasks WHERE job=? AND status=? AND expires<=?',
                                      (job, 'running', now)).fetchall()
            for t in expired:
                state = 'paused' if t['kind'] == 'external' or t['attempts'] >= 3 else 'queued'
                self.db.execute('UPDATE local_tasks SET status=?,lease=NULL,expires=NULL WHERE job=? AND id=?',
                                (state, job, t['id']))
            if any(t['kind'] == 'external' or t['attempts'] >= 3 for t in expired):
                self.db.execute("UPDATE local_jobs SET status='paused' WHERE id=?", (job,))
                return None
            rows = self.db.execute('SELECT id,status,deps FROM local_tasks WHERE job=? ORDER BY id', (job,)).fetchall()
            completed = {r['id'] for r in rows if r['status'] == 'completed'}
            for t in rows:
                if t['status'] != 'queued' or not set(json.loads(t['deps'])) <= completed:
                    continue
                t = self.db.execute('SELECT * FROM local_tasks WHERE job=? AND id=?', (job,t['id'])).fetchone()
                # This milestone has no authorized external runner: never claim API work.
                if t['kind'] == 'external':
                    self.db.execute("UPDATE local_tasks SET status='paused' WHERE job=? AND id=?", (job, t['id']))
                    self.db.execute("UPDATE local_jobs SET status='paused' WHERE id=?", (job,))
                    return None
                lease = secrets.token_hex(32)
                self.db.execute("UPDATE local_tasks SET status='running',lease=?,expires=?,attempts=attempts+1 WHERE job=? AND id=?",
                                (lease, now + lease_seconds, job, t['id']))
                self.db.execute("UPDATE local_jobs SET status='running' WHERE id=?", (job,))
                return {**dict(t), 'status': 'running', 'lease': lease,
                        'expires': now + lease_seconds, 'attempts': t['attempts'] + 1,
                        'checkpoint': json.loads(t['checkpoint']), 'input': json.loads(t['input_json'])}
            return None

    def claim_external(self, owner, job, task, authorization_sha256, *, lease_seconds=120, transfer=None):
        """Explicit in-process consent boundary, not remote authentication.

        Reserve once before dispatch. Neither resume nor an expired lease can erase
        this reservation and replay an external effect. Default claim stays closed.
        """
        if (not isinstance(authorization_sha256, str)
                or not re.fullmatch('[a-f0-9]{64}', authorization_sha256)
                or type(lease_seconds) is not int or not 1 <= lease_seconds <= 300):
            raise ValueError('Invalid external authorization or lease')
        with self.transaction():
            j = self._job(owner, job)
            t = self.db.execute('SELECT * FROM local_tasks WHERE job=? AND id=?',
                                (job, identifier(task))).fetchone()
            if t is None or t['kind'] != 'external':
                raise ValueError('External task unavailable')
            payload = json.loads(t['input_json'])
            if isinstance(payload, dict) and payload.get('handoff') == 'office.multi-stage.v1':
                # Only the trusted embedding orchestrator may construct a resolved
                # transfer. The immutable plan and exact content are both bound.
                if not isinstance(transfer, dict):
                    raise PermissionError('Resolved transfer required')
                unsigned = {k: v for k, v in transfer.items() if k != 'authorization_sha256'}
                if (transfer.get('schema') != 'office.multi-transfer.v1'
                        or transfer.get('owner') != owner or transfer.get('job') != job
                        or transfer.get('stage') != task
                        or transfer.get('plan_sha256') != hashlib.sha256(encoded(payload).encode()).hexdigest()
                        or not isinstance(transfer.get('payload'), dict)
                        or transfer['payload'].get('role') != t['role']
                        or hashlib.sha256(encoded(unsigned).encode()).hexdigest() != authorization_sha256):
                    raise PermissionError('Resolved transfer does not match plan and consent')
                payload = transfer
            elif transfer is not None:
                raise PermissionError('Unexpected resolved transfer')
            if (not isinstance(payload, dict)
                    or payload.get('authorization_sha256') != authorization_sha256):
                raise PermissionError('Exact-content external consent required')
            request_id = identifier(payload.get('request_id'))
            if t['status'] == 'running' and t['expires'] <= self.clock():
                self.db.execute("UPDATE local_tasks SET status='paused',lease=NULL,expires=NULL WHERE job=? AND id=?", (job, task))
                self.db.execute("UPDATE local_jobs SET status='paused' WHERE id=?", (job,))
                return None
            if j['status'] not in ('queued', 'running') or t['status'] != 'queued':
                return None
            if self.db.execute('SELECT 1 FROM local_external_attempts WHERE job=? AND task=?',
                               (job, task)).fetchone():
                self.db.execute("UPDATE local_tasks SET status='paused' WHERE job=? AND id=?", (job, task))
                self.db.execute("UPDATE local_jobs SET status='paused' WHERE id=?", (job,))
                return None
            completed = {row['id'] for row in self.db.execute(
                "SELECT id FROM local_tasks WHERE job=? AND status='completed'", (job,))}
            if not set(json.loads(t['deps'])) <= completed:
                return None
            lease = secrets.token_hex(32)
            now = self.clock()
            checkpoint = {'status': 'dispatch_reserved', 'request_id': request_id,
                          'authorization_sha256': authorization_sha256}
            self.db.execute('INSERT INTO local_external_attempts VALUES(?,?,?,?,?,?)',
                            (job, task, request_id, authorization_sha256, 'reserved', now))
            self.db.execute("""UPDATE local_tasks SET status='running',lease=?,expires=?,
                attempts=attempts+1,checkpoint=? WHERE job=? AND id=?""",
                (lease, now + lease_seconds, encoded(checkpoint), job, task))
            self.db.execute("UPDATE local_jobs SET status='running' WHERE id=?", (job,))
            return {**dict(t), 'status': 'running', 'lease': lease,
                    'expires': now + lease_seconds, 'attempts': t['attempts'] + 1,
                    'checkpoint': checkpoint, 'input': payload}

    def save(self, owner, job, task, lease, checkpoint, *, status='running'):
        if status not in STATES - {'queued', 'waiting_approval'}:
            raise ValueError('Invalid worker state')
        raw = encoded(checkpoint)
        with self.transaction():
            j = self._job(owner, job)
            if j['status'] != 'running':
                raise PermissionError('Job not running')
            changed = self.db.execute('''UPDATE local_tasks SET checkpoint=?,status=?,
                lease=CASE WHEN ?='running' THEN lease ELSE NULL END
                WHERE job=? AND id=? AND status='running' AND lease=? AND expires>?''',
                (raw, status, status, job, identifier(task), lease, self.clock())).rowcount
            if changed != 1:
                raise PermissionError('Expired or stale task lease')
            self.db.execute('UPDATE local_external_attempts SET status=? WHERE job=? AND task=?',
                            (status, job, task))
            if status in ('paused', 'failed'):
                self.db.execute('UPDATE local_jobs SET status=? WHERE id=?', (status, job))
            elif not self.db.execute("SELECT 1 FROM local_tasks WHERE job=? AND status!='completed'", (job,)).fetchone():
                self.db.execute("UPDATE local_jobs SET status='waiting_approval' WHERE id=?", (job,))

    def resume(self, owner, job):
        """Explicit local action; external tasks are still blocked by claim()."""
        with self.transaction():
            if self._job(owner, job)['status'] != 'paused':
                raise ValueError('Only paused jobs can resume')
            self.db.execute("UPDATE local_tasks SET status='queued',attempts=0 WHERE job=? AND status='paused'", (job,))
            self.db.execute("UPDATE local_jobs SET status='queued' WHERE id=?", (job,))

    def cancel_code_job(self, owner, job):
        """Stop future local stages and invalidate active leases; keep receipts intact."""
        with self.transaction():
            row = self._job(owner, job)
            if row['status'] == 'cancelled':
                return 'cancelled'
            if row['status'] not in ('queued', 'running', 'paused', 'waiting_approval'):
                raise ValueError('Job can no longer be cancelled')
            if self.db.execute("SELECT 1 FROM local_tasks WHERE job=? AND kind!='code'", (job,)).fetchone():
                raise ValueError('Cancellation is limited to local code jobs')
            self.db.execute("""UPDATE local_tasks SET status='cancelled',lease=NULL,expires=NULL
                               WHERE job=? AND status NOT IN ('completed','failed')""", (job,))
            self.db.execute("UPDATE local_jobs SET status='cancelled' WHERE id=?", (job,))
            return 'cancelled'

    def review_digest(self, owner, job):
        """Bind an explicit human decision to the exact stored local result."""
        if self._job(owner, job)['status'] != 'waiting_approval':
            raise ValueError('Only completed jobs can be reviewed')
        return hashlib.sha256(encoded({'owner': owner, 'result': self.snapshot(owner, job)}).encode()).hexdigest()

    def decide(self, owner, job, review_sha256, *, approved):
        if (type(approved) is not bool or not isinstance(review_sha256, str)
                or not re.fullmatch('[a-f0-9]{64}', review_sha256)):
            raise ValueError('Explicit approval and result digest required')
        with self.transaction():
            self._job(owner, job)
            previous = self.db.execute('SELECT * FROM local_approvals WHERE job=?', (job,)).fetchone()
            if previous:
                if previous['review_sha256'] != review_sha256 or bool(previous['approved']) != approved:
                    raise ValueError('A conflicting approval decision already exists')
                return 'approved' if approved else 'rejected'
            if not hmac.compare_digest(self.review_digest(owner, job), review_sha256):
                raise PermissionError('Stored result changed; review it before deciding')
            status = 'approved' if approved else 'rejected'
            self.db.execute('INSERT INTO local_approvals VALUES(?,?,?,?)',
                            (job, review_sha256, int(approved), self.clock()))
            self.db.execute('UPDATE local_jobs SET status=? WHERE id=?', (status, job))
            return status

    def task_input(self, owner, job, task):
        self._job(owner, job)
        row = self.db.execute('SELECT input_json FROM local_tasks WHERE job=? AND id=?',
                              (job, identifier(task))).fetchone()
        if row is None:
            raise PermissionError('Task unavailable')
        return json.loads(row['input_json'])

    def snapshot(self, owner, job):
        j = self._job(owner, job)
        rows = self.db.execute('SELECT id,role,kind,deps,status,attempts,checkpoint FROM local_tasks WHERE job=? ORDER BY id',
                               (job,)).fetchall()
        return {'id': job, 'status': j['status'], 'tasks': [
            {**dict(t), 'deps': json.loads(t['deps']), 'checkpoint': json.loads(t['checkpoint'])} for t in rows]}
