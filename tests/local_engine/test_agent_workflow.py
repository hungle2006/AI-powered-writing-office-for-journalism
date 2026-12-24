"""Offline integration: real account gateway/provider wire adapter, fake HTTP only."""
import copy
from functools import partial
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

WEB = str(Path(__file__).resolve().parents[2] / 'web' / 'vercel-office')
if WEB not in sys.path:
    sys.path.insert(0, WEB)
import account_ai
import live_ai
from services.local_engine.agent_workflow import AccountGateway, decide, request, run
from services.local_engine.files import Denied, FolderGrant, csv_evidence
from services.local_engine.queue import Queue

OWNER = '11111111-1111-1111-1111-111111111111'
OTHER = '22222222-2222-2222-2222-222222222222'
NOW = 1796370000
SESSION = 'd' * 64
A = {'provider': 'Groq', 'model': 'offline-model', 'connection': 'one'}
B = {'provider': 'OpenRouter Free', 'model': 'offline/model:free', 'connection': 'two'}
ENV = {'OFFICE_AI_ACCOUNT_ENABLED': '1', 'OFFICE_AI_ACCOUNT_OWNERS': OWNER,
       'OFFICE_AI_KEY_A': 'offline-fixture-key-a', 'OFFICE_AI_KEY_B': 'offline-fixture-key-b',
       'OFFICE_AI_FREE_CONNECTIONS': json.dumps([
           {**A, 'key_env': 'OFFICE_AI_KEY_A', 'free_confirmed': True, 'approved_until': NOW+1000},
           {**B, 'key_env': 'OFFICE_AI_KEY_B', 'free_confirmed': True, 'approved_until': NOW+1000}])}


class AgentWorkflow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'state.sqlite'
        self.now = NOW
        self.q = Queue(self.path, clock=lambda: self.now)
        self.addCleanup(self.q.close)
        source = Path(self.temp.name) / 'source'
        source.mkdir()
        (source / 'results.csv').write_text('score\n1.1\n2.3\n', encoding="utf-8")
        with FolderGrant(source) as grant:
            self.pack = csv_evidence(grant, 'results.csv', split='test')
        self.ids = [self.pack['facts'][0]['id']]
        self.subject, self.env = 'Kết quả kiểm tra', dict(ENV)
        self.bridge_calls, self.http_calls, self.reservations = [], [], {}
        self.owner, self.finish_error = OWNER, False
        self.failures = []
        self.response = f'Trung bình mô tả là 1.7. [{self.ids[0]}]'
        self.dispatch = partial(account_ai.dispatch_account, env=self.env, clock=lambda: self.now)
        self.gateway = AccountGateway(self.bridge, SESSION, owner_for=account_ai.owner_for,
                                      dispatch_account=self.dispatch)
        self.http_patch = patch.object(live_ai, 'build_opener', return_value=self)
        self.http_patch.start()
        self.addCleanup(self.http_patch.stop)

    def bridge(self, action, **kwargs):
        self.bridge_calls.append((action, kwargs))
        if action == 'status':
            return {'user': {'id': self.owner}}
        if action == 'ai_quota_reserve':
            key = kwargs['request_id']
            if key in self.reservations:
                return {'granted': False, 'status': self.reservations[key]}
            self.reservations[key] = 'reserved'
            return {'granted': True}
        if action == 'ai_quota_finish':
            if self.finish_error:
                raise RuntimeError('upstream-private-detail')
            self.reservations[kwargs['request_id']] = kwargs['status']
            return {'status': kwargs['status']}
        self.fail('Unexpected cloud action')

    def open(self, req, timeout):
        self.http_calls.append((req.full_url, json.loads(req.data), timeout))
        if self.failures:
            failure = self.failures.pop(0)
            if failure:
                if failure == 'timeout':
                    raise URLError('private-provider-detail')
                raise HTTPError(req.full_url, failure, 'provider-private-detail', {}, io.BytesIO(b'secret'))
        return io.BytesIO(json.dumps({'choices': [{'finish_reason': 'stop',
                            'message': {'content': self.response}}]}).encode())

    def transfer(self, **kwargs):
        return request(self.pack, self.subject, self.ids, role='sofia', primary=A, **kwargs)

    def execute(self, key='one', **kwargs):
        approval = kwargs.pop('approved_sha256') if 'approved_sha256' in kwargs else self.transfer(**kwargs)['authorization_sha256']
        return run(self.q, self.gateway, key, self.pack, self.subject, self.ids,
                   role='sofia', primary=A, approved_sha256=approval, **kwargs)

    def test_real_gateway_and_wire_adapter_checkpoint_human_approval_and_restart(self):
        result = self.execute()
        self.assertEqual(result['status'], 'waiting_approval')
        self.assertEqual(len(self.http_calls), 1)
        self.assertEqual(self.http_calls[0][0], live_ai.ENDPOINTS['Groq'])
        self.assertIn(self.ids[0], self.http_calls[0][1]['messages'][1]['content'])
        checkpoint = result['tasks'][0]['checkpoint']
        self.assertEqual(checkpoint['text'], self.response)
        self.assertEqual(checkpoint['source_sha256'], self.pack['source_sha256'])
        self.assertEqual(checkpoint['selection_sha256'], self.transfer()['selection_sha256'])
        self.assertEqual(checkpoint['evidence_ids'], self.ids)
        self.assertEqual(checkpoint['cited_ids'], self.ids)
        for secret in (SESSION, 'offline-fixture-key-a', 'offline-fixture-key-b'):
            self.assertNotIn(secret, json.dumps(result))
            self.assertNotIn(secret.encode(), self.path.read_bytes())
        reopened = Queue(self.path, clock=lambda: self.now)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.snapshot(OWNER, result['id'])['tasks'][0]['checkpoint']['text'], self.response)
        self.assertEqual(self.execute()['id'], result['id'])
        self.assertEqual(len(self.http_calls), 1)
        self.assertEqual(reopened.decide(OWNER, result['id'], result['review_sha256'], approved=True), 'approved')
        self.assertEqual(reopened.decide(OWNER, result['id'], result['review_sha256'], approved=True), 'approved')
        self.assertEqual(reopened.snapshot(OWNER, result['id'])['status'], 'approved')
        self.assertEqual(self.execute()['status'], 'approved')
        self.assertEqual(len(self.http_calls), 1)

    def test_missing_or_changed_transfer_consent_sends_nothing(self):
        with self.assertRaises(PermissionError):
            self.execute(approved_sha256=None)
        old = self.transfer()['authorization_sha256']
        self.pack['facts'][0]['mean'] = '99'
        with self.assertRaises(PermissionError):
            self.execute(approved_sha256=old)
        self.assertEqual(self.http_calls, [])
        self.assertEqual(self.reservations, {})

    def test_429_only_fallback_and_both_quota_exhausted_remain_held(self):
        self.failures = [429, None]
        result = self.execute(fallback=B)
        self.assertEqual(result['status'], 'waiting_approval')
        self.assertEqual(len(self.http_calls), 2)
        self.assertEqual(result['tasks'][0]['checkpoint']['provider'], 'OpenRouter Free')
        self.failures = [429, 429]
        held = self.execute(key='two', fallback=B)
        self.assertEqual(held['status'], 'paused')
        self.q.resume(OWNER, held['id'])
        self.execute(key='two', fallback=B)
        self.assertEqual(len(self.http_calls), 4)

    def test_ambiguous_timeout_503_and_quota_finish_error_never_replay(self):
        for index, failure in enumerate(('timeout', 503, None)):
            with self.subTest(failure=failure):
                self.failures = [failure]
                self.finish_error = failure is None
                before = len(self.http_calls)
                result = self.execute(key=f'unknown{index}', fallback=B)
                self.assertEqual(result['status'], 'paused')
                self.assertEqual(len(self.http_calls), before+1)
                self.assertNotIn('private-detail', json.dumps(result))
                self.q.resume(OWNER, result['id'])
                self.execute(key=f'unknown{index}', fallback=B)
                self.assertEqual(len(self.http_calls), before+1)

    def test_disabled_expired_policy_and_changed_session_owner_send_nothing(self):
        for key, change in [('disabled', {'OFFICE_AI_ACCOUNT_ENABLED': '0'}),
                            ('expired', {'OFFICE_AI_FREE_CONNECTIONS': json.dumps([
                                {**A, 'key_env': 'OFFICE_AI_KEY_A', 'free_confirmed': True,
                                 'approved_until': NOW}])})]:
            self.env.clear()
            self.env.update({**ENV, **change})
            self.assertEqual(self.execute(key=key)['status'], 'paused')
        self.env.clear()
        self.env.update(ENV)
        self.owner = OTHER
        with self.assertRaises(PermissionError):
            self.execute(key='changed-owner')
        self.assertEqual(self.http_calls, [])

    def test_unknown_or_missing_citations_are_saved_as_candidates_and_held(self):
        for index, draft in enumerate(('Không có trích dẫn.', '[ev-'+'f'*64+']')):
            self.response = draft
            result = self.execute(key=f'citation{index}')
            self.assertEqual(result['status'], 'paused')
            self.assertEqual(result['tasks'][0]['checkpoint']['text'], draft)
            with self.assertRaises(ValueError):
                self.q.review_digest(OWNER, result['id'])

    def test_crash_and_expired_external_lease_are_not_dispatched_again(self):
        before = self.gateway.execute
        def interrupted(*args):
            raise KeyboardInterrupt()
        self.gateway.execute = interrupted
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        self.gateway.execute = before
        running = self.execute()
        self.assertEqual(running['status'], 'running')
        self.assertEqual(running['tasks'][0]['checkpoint']['status'], 'dispatch_reserved')
        self.now += 121
        held = self.execute()
        self.assertEqual(held['status'], 'paused')
        self.q.resume(OWNER, held['id'])
        self.assertEqual(self.execute()['status'], 'paused')
        self.assertEqual(self.http_calls, [])

    def test_approval_owner_stale_hash_rejection_and_no_publication(self):
        result = self.execute()
        for method, args in ((self.q.review_digest, (OTHER, result['id'])),
                             (self.q.decide, (OTHER, result['id'], result['review_sha256']))):
            with self.assertRaises(PermissionError):
                method(*args, **({'approved': True} if method == self.q.decide else {}))
        with self.assertRaises(PermissionError):
            self.q.decide(OWNER, result['id'], '0'*64, approved=True)
        self.assertEqual(self.q.decide(OWNER, result['id'], result['review_sha256'], approved=False), 'rejected')
        with self.assertRaises(ValueError):
            self.q.decide(OWNER, result['id'], result['review_sha256'], approved=True)
        self.assertEqual({action for action, _ in self.bridge_calls}, {'status', 'ai_quota_reserve', 'ai_quota_finish'})

    def test_concurrent_connections_reserve_only_one_external_dispatch(self):
        approval = self.transfer()['authorization_sha256']
        def execute(_):
            queue = Queue(self.path, clock=lambda: self.now)
            try:
                return run(queue, self.gateway, 'concurrent', self.pack, self.subject, self.ids,
                           role='sofia', primary=A, approved_sha256=approval)
            finally:
                queue.close()
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(execute, range(2)))
        self.assertEqual(results[0]['id'], results[1]['id'])
        self.assertEqual(len(self.http_calls), 1)

    def test_late_provider_response_is_held_without_overriding_expired_lease(self):
        original = self.gateway.execute
        def slow(*args):
            response = original(*args)
            self.now += 121
            return response
        self.gateway.execute = slow
        result = self.execute()
        self.assertEqual(result['status'], 'paused')
        self.assertEqual(result['tasks'][0]['checkpoint']['status'], 'dispatch_reserved')
        self.q.resume(OWNER, result['id'])
        self.assertEqual(self.execute()['status'], 'paused')
        self.assertEqual(len(self.http_calls), 1)

    def test_stored_result_change_invalidates_earlier_human_approval(self):
        result = self.execute()
        checkpoint = result['tasks'][0]['checkpoint']
        checkpoint['text'] = 'Updated candidate; review again.'
        self.q.db.execute('UPDATE local_tasks SET checkpoint=? WHERE job=? AND id=?',
                          (json.dumps(checkpoint), result['id'], 'draft'))
        with self.assertRaises(PermissionError):
            self.q.decide(OWNER, result['id'], result['review_sha256'], approved=True)
        new_digest = self.q.review_digest(OWNER, result['id'])
        self.assertNotEqual(new_digest, result['review_sha256'])
        self.assertEqual(self.q.decide(OWNER, result['id'], new_digest, approved=False), 'rejected')

    def test_changed_session_cannot_read_saved_result_or_approve_it(self):
        result = self.execute()
        self.owner = OTHER
        with self.assertRaises(PermissionError):
            self.execute()
        with self.assertRaises(PermissionError):
            decide(self.q, self.gateway, result['id'], result['review_sha256'], approved=True)
        self.assertEqual(self.q.snapshot(OWNER, result['id'])['status'], 'waiting_approval')
        self.assertEqual(len(self.http_calls), 1)

    def test_context_limit_and_default_external_claim_stay_closed(self):
        self.pack['facts'][0]['text'] = 'x'*4000
        self.pack['facts'][0]['method'] = 'y'*3000
        with self.assertRaises(Denied):
            self.transfer()
        self.assertEqual(self.http_calls, [])
        job = self.q.submit(OWNER, 'unapproved', [{'id': 'draft', 'role': 'sofia', 'kind': 'external'}])
        self.assertIsNone(self.q.claim(OWNER, job))
        self.assertEqual(self.q.snapshot(OWNER, job)['status'], 'paused')


if __name__ == '__main__':
    unittest.main()
