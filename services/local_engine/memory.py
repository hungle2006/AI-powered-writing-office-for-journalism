"""Explicit, bounded local memory for trusted account-bound embedding code.

Project is an owner-local namespace, NOT proof of membership in a cloud project.
Role scopes guide retrieval; the owner may inspect their own role-scoped notes.
Notes and AI candidates are never independently verified evidence or instructions.
No network, automatic save, external API or background retention worker.
"""
import hashlib
import hmac
import json
import secrets
import unicodedata

from .queue import ROLES, encoded, identifier

SCOPES = ROLES | {'shared'}
MAX_DAYS = 90
MAX_NOTE = 4000


def _hash(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def _text(value, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or any(ord(c) < 32 and c not in '\n\r\t' or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError('Invalid or oversized memory text')
    return value


def _fold(value):
    if value.isascii():
        return value.lower()
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold().replace('đ','d'))
                   if unicodedata.category(c) != 'Mn')


class Memory:
    def __init__(self, queue, gateway):
        self.queue, self.gateway = queue, gateway

    def _owner(self):
        return identifier(self.gateway.verified_owner())

    def _prepare(self, project, scope, title, text, days, provenance):
        if scope not in SCOPES or type(days) is not int or not 1 <= days <= MAX_DAYS:
            raise ValueError('Invalid memory scope or retention')
        note = {'schema': 'office.memory.v1', 'owner': self._owner(),
                'project': identifier(project), 'scope': scope,
                'title': _text(title, 180), 'text': _text(text, MAX_NOTE),
                'days': days, 'provenance': provenance}
        return {'note': note, 'approval_sha256': _hash(note)}

    def prepare_note(self, project, scope, title, text, *, days=30):
        """Display the entire note before obtaining explicit save approval."""
        return self._prepare(project, scope, title, text, days,
                             {'kind': 'user_note', 'verification': 'not independently verified'})

    def prepare_result(self, project, scope, job, stage, *, days=30):
        """Explicitly select one candidate from an owner-approved local job."""
        owner = self._owner()
        snapshot = self.queue.snapshot(owner, job)
        if snapshot['status'] != 'approved':
            raise PermissionError('Only a human-approved local job can be retained as a result')
        task = next((t for t in snapshot['tasks'] if t['id'] == stage), None)
        if (task is None or task['status'] != 'completed'
                or task['checkpoint'].get('status') not in ('candidate', 'drafted')
                or not isinstance(task['checkpoint'].get('text'), str)):
            raise ValueError('No completed text candidate')
        cp = task['checkpoint']
        return self._prepare(project, scope, 'Agent result: ' + task['role'], cp['text'], days,
                             {'kind': 'approved_candidate', 'job': job, 'stage': stage,
                              'checkpoint_sha256': _hash(cp),
                              'verification': 'human-reviewed candidate, not independent fact verification'})

    def save(self, prepared, *, approved_sha256):
        """Revalidate the exact note and owner, with no implicit retention extension."""
        if not isinstance(prepared, dict) or set(prepared) != {'note','approval_sha256'}:
            raise ValueError('Prepared memory required')
        note = prepared['note']
        if not isinstance(note, dict) or note.get('owner') != self._owner():
            raise PermissionError('Memory owner mismatch')
        provenance = note.get('provenance')
        if not isinstance(provenance, dict):
            raise ValueError('Invalid provenance')
        if provenance.get('kind') == 'user_note':
            fresh = self.prepare_note(note['project'], note['scope'], note['title'], note['text'], days=note['days'])
        elif provenance.get('kind') == 'approved_candidate':
            fresh = self.prepare_result(note['project'], note['scope'], provenance['job'], provenance['stage'], days=note['days'])
        else:
            raise ValueError('Invalid provenance')
        if (fresh != prepared or not isinstance(approved_sha256,str)
                or not hmac.compare_digest(fresh['approval_sha256'],approved_sha256)):
            raise PermissionError('Review and authorize the exact note before saving')
        owner, project = note['owner'], note['project']
        now = self.queue.clock()
        db = self.queue.db
        with self.queue.transaction():
            db.execute('DELETE FROM local_agent_memory WHERE owner=? AND expires<=?', (owner, now))
            fingerprint = fresh['approval_sha256']
            prior = db.execute('SELECT id FROM local_agent_memory WHERE owner=? AND project=? AND fingerprint=?',
                               (owner,project,fingerprint)).fetchone()
            if prior:
                return prior['id']
            if (db.execute('SELECT count(*) FROM local_agent_memory WHERE owner=? AND project=?',(owner,project)).fetchone()[0]>=200
                    or db.execute('SELECT count(*) FROM local_agent_memory WHERE owner=?',(owner,)).fetchone()[0]>=1000):
                raise ValueError('Memory capacity reached; remove unused notes')
            key = secrets.token_hex(16)
            db.execute('INSERT INTO local_agent_memory VALUES(?,?,?,?,?,?,?,?,?,?)',
                       (key,owner,project,note['scope'],note['title'],note['text'],
                        encoded(provenance),fingerprint,now,now+note['days']*86400))
            return key

    @staticmethod
    def _view(row):
        return {'id': row['id'], 'scope': row['scope'], 'title': row['title'],
                'text': row['content'], 'provenance': json.loads(row['provenance']),
                'created': row['created'], 'expires': row['expires']}

    def search(self, project, role, query='', *, limit=20):
        """Vietnamese accent-insensitive local retrieval; no embeddings or AI calls."""
        owner, project = self._owner(), identifier(project)
        if role not in ROLES or type(limit) is not int or not 1<=limit<=50:
            raise ValueError('Invalid retrieval scope')
        if not isinstance(query,str) or len(query)>180:
            raise ValueError('Invalid query')
        tokens = _fold(query).split()
        rows = self.queue.db.execute('''SELECT * FROM local_agent_memory
            WHERE owner=? AND project=? AND scope IN ('shared',?) AND expires>?
            ORDER BY created DESC,id''',(owner,project,role,self.queue.clock())).fetchall()
        results = []
        for row in rows:
            if tokens:
                folded = _fold(row['title']+' '+row['content'])
                if not all(t in folded for t in tokens):
                    continue
            results.append(self._view(row))
            if len(results)==limit:
                break
        return results

    def select(self, project, role, ids):
        """Resolve only exact selected live IDs; missing/revoked/foreign IDs fail closed."""
        owner, project = self._owner(), identifier(project)
        if (role not in ROLES or not isinstance(ids,list) or not 1<=len(ids)<=8
                or len(set(map(identifier,ids)))!=len(ids)):
            raise ValueError('Explicit unique memory IDs required')
        now = self.queue.clock()
        notes = []
        for key in ids:
            row = self.queue.db.execute('''SELECT * FROM local_agent_memory
                WHERE id=? AND owner=? AND project=? AND scope IN ('shared',?) AND expires>?''',
                (key,owner,project,role,now)).fetchone()
            if row is None:
                raise PermissionError('Selected memory unavailable')
            notes.append(self._view(row))
        if len(encoded(notes))>3000:
            raise ValueError('Memory context budget exceeded; select fewer or shorter notes')
        return notes

    def delete(self, project, key):
        """Logical deletion of this owner's note, not erasure from backups or past outputs."""
        with self.queue.transaction():
            return self.queue.db.execute('DELETE FROM local_agent_memory WHERE owner=? AND project=? AND id=?',
                (self._owner(),identifier(project),identifier(key))).rowcount==1

    def purge_expired(self):
        """Explicit owner-scoped housekeeping; expired notes are already inaccessible."""
        with self.queue.transaction():
            return self.queue.db.execute('DELETE FROM local_agent_memory WHERE owner=? AND expires<=?',
                (self._owner(),self.queue.clock())).rowcount
