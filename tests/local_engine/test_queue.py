import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from services.local_engine.queue import Queue, validate_dag
from services.local_engine.files import FolderGrant, csv_evidence


def task(key, deps=(), role='kai', kind='code', payload=None):
    return {'id': key, 'deps': list(deps), 'role': role, 'kind': kind, 'input': payload or {}}


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / 'state.sqlite')
        self.now = 100
        self.q = Queue(self.path, clock=lambda: self.now)
        self.addCleanup(self.q.close)

    def finish(self, claim, data=None):
        self.q.save('alice', claim['job'], claim['id'], claim['lease'], data or {'ok': True}, status='completed')

    def test_cycle_unknown_role_duplicate_and_empty_rejected(self):
        for dag in ([], [task('a', ('b',)), task('b', ('a',))], [task('a', ('missing',))],
                    [task('a'), task('a')], [task('a', role='unknown')]):
            with self.subTest(dag=dag), self.assertRaises(ValueError):
                validate_dag(dag)

    def test_fanout_fanin_approval(self):
        job = self.q.submit('alice', 'run1', [task('plan', role='atlas'), task('a', ('plan',)),
                                           task('b', ('plan',)), task('merge', ('a', 'b'), role='emma')])
        self.finish(self.q.claim('alice', job))
        a, b = self.q.claim('alice', job), self.q.claim('alice', job)
        self.assertEqual({a['id'], b['id']}, {'a', 'b'})
        self.assertIsNone(self.q.claim('alice', job))
        self.finish(a)
        self.assertIsNone(self.q.claim('alice', job))
        self.finish(b)
        self.finish(self.q.claim('alice', job))
        self.assertEqual(self.q.snapshot('alice', job)['status'], 'waiting_approval')

    def test_claim_projection_keeps_selected_payload_and_checkpoint(self):
        job=self.q.submit('alice','projected',[task('a'),task('b',('a',),payload={'data':'payload'})])
        self.finish(self.q.claim('alice',job),{'text':'x'*200_000})
        claim=self.q.claim('alice',job,lease_seconds=1)
        self.assertEqual(claim['id'],'b')
        self.q.save('alice',job,'b',claim['lease'],{'offset':42})
        self.now+=2
        resumed=self.q.claim('alice',job)
        self.assertEqual(resumed['checkpoint'],{'offset':42})
        self.assertEqual(resumed['input'],{'data':'payload'})

    def test_idempotency_and_input_conflict(self):
        job = self.q.submit('alice', 'run1', [task('a', payload={'file': 'one.csv'})])
        self.assertEqual(job, self.q.submit('alice', 'run1', [task('a', payload={'file': 'one.csv'})]))
        with self.assertRaises(ValueError):
            self.q.submit('alice', 'run1', [task('a', payload={'file': 'two.csv'})])

    def test_owner_isolation(self):
        job = self.q.submit('alice', 'run1', [task('a')])
        for operation in (self.q.snapshot, self.q.claim, self.q.resume):
            with self.assertRaises(PermissionError):
                operation('bob', job)

    def test_restart_checkpoint_and_fenced_lease(self):
        job = self.q.submit('alice', 'run1', [task('a')])
        a = self.q.claim('alice', job, lease_seconds=10)
        self.q.save('alice', job, a['id'], a['lease'], {'offset': 42})
        self.now = 111
        with self.assertRaises(PermissionError):
            self.finish(a)
        other = Queue(self.path, clock=lambda: self.now)
        self.addCleanup(other.close)
        b = other.claim('alice', job)
        self.assertEqual(b['checkpoint'], {'offset': 42})
        self.assertNotEqual(a['lease'], b['lease'])
        with self.assertRaises(PermissionError):
            self.finish(a)
        other.save('alice', job, b['id'], b['lease'], {'done': True}, status='completed')

    def test_attempt_budget_pauses(self):
        job = self.q.submit('alice', 'run1', [task('a')])
        for _ in range(3):
            self.assertIsNotNone(self.q.claim('alice', job, lease_seconds=1))
            self.now += 2
        self.assertIsNone(self.q.claim('alice', job))
        self.assertEqual(self.q.snapshot('alice', job)['status'], 'paused')
        self.q.resume('alice', job)
        self.assertIsNotNone(self.q.claim('alice', job))

    def test_external_is_fail_closed(self):
        job = self.q.submit('alice', 'run1', [task('a', kind='external')])
        self.assertIsNone(self.q.claim('alice', job))
        self.assertEqual(self.q.snapshot('alice', job)['status'], 'paused')

    def test_no_double_claim_across_connections(self):
        job = self.q.submit('alice', 'run1', [task('a')])
        def claim(_):
            q = Queue(self.path, clock=lambda: 100)
            try:
                return q.claim('alice', job)
            finally:
                q.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(claim, range(2)))
        self.assertEqual(sum(r is not None for r in results), 1)

    def test_evidence_checkpoint_integration(self):
        folder = Path(self.temp.name) / 'experiment'
        folder.mkdir()
        (folder / 'results.csv').write_text('precision,recall\n0.8,0.6\n1.0,0.8\n')
        job = self.q.submit('alice', 'experiment', [task('extract', role='kai'), task('verify', ('extract',), role='hugo')])
        claim = self.q.claim('alice', job)
        with FolderGrant(folder) as grant:
            evidence = csv_evidence(grant, 'results.csv', split='validation')
        self.finish(claim, evidence)
        self.assertEqual(evidence['facts'][0]['mean'], '0.9')
        self.assertEqual(evidence['facts'][1]['mean'], '0.7')
        self.finish(self.q.claim('alice', job), {'checked_evidence': evidence['facts'][0]['id']})
        other = Queue(self.path)
        self.addCleanup(other.close)
        saved = other.snapshot('alice', job)
        self.assertEqual(saved['status'], 'waiting_approval')
        self.assertEqual(saved['tasks'][0]['checkpoint']['source_sha256'], evidence['source_sha256'])

    def test_state_permissions_and_symlink_denied(self):
        self.assertEqual(Path(self.path).stat().st_mode & 0o777, 0o600)
        alias = Path(self.temp.name) / 'alias.sqlite'
        alias.symlink_to(self.path)
        with self.assertRaises(ValueError):
            Queue(alias)
        shared = Path(self.temp.name) / 'shared.sqlite'
        shared.touch(mode=0o644)
        shared.chmod(0o644)
        with self.assertRaises(ValueError):
            Queue(shared)


if __name__ == '__main__':
    unittest.main()
