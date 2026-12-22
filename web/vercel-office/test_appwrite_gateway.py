import unittest
from appwrite_gateway import dispatch, ENDPOINT, SCHEMA, available
from scientific_runtime import EngineProblem

OWNER = 'owner'
ENV = {'VERCEL_ENV': 'production', 'OFFICE_SCIENTIFIC_ENABLED': '1', 'OFFICE_INTELLIGENCE_OWNER_ID': OWNER,
       'OFFICE_APPWRITE_STATS_ENDPOINT': ENDPOINT, 'OFFICE_APPWRITE_STATS_KEY': 'a'*64}
PROJECT = {'revision': 3, 'draft': 'Never exported'}
REQ = {'action': 'scientific_appwrite_preview', 'id': 'project', 'revision': 3,
       'parameters': {'method': 'descriptive', 'values': [2, 4, 6], 'include_variance': True}}
RESULT = {'schema': SCHEMA, 'method': 'descriptive', 'n': 3, 'mean': 4, 'median': 4, 'sample_sd': 2.0,
          'sample_variance': 4, 'min': 2, 'max': 6, 'llm_calls': 0, 'ai_tokens': 0,
          'limitation': 'Descriptive statistics only; no hypothesis test or causal conclusion.'}


class AppwriteGatewayTests(unittest.TestCase):
    def preview(self):
        return dispatch(PROJECT, REQ, OWNER, ENV)

    def execute(self, approved, send, **overrides):
        return dispatch(PROJECT, {**REQ, 'action': 'scientific_appwrite_execute', 'consent': True,
                                  'destination': ENDPOINT, 'approved_sha256': approved, **overrides}, OWNER, ENV, send=send)

    def test_preview_exact_numeric_only(self):
        p = self.preview()
        self.assertEqual(p['payload'], {'schema': SCHEMA, **REQ['parameters']})
        self.assertFalse(p['network_used'])
        self.assertNotIn('Never exported', str(p))

    def test_send_once_and_match(self):
        calls = []
        def send(body, key):
            calls.append(body)
            self.assertEqual(key, ENV['OFFICE_APPWRITE_STATS_KEY'])
            return RESULT
        self.assertEqual(self.execute(self.preview()['approved_sha256'], send)['verification'], 'exact_local_match')
        self.assertEqual(calls, [self.preview()['payload']])
        with self.assertRaises(EngineProblem):
            self.execute('bad', send)
        with self.assertRaises(EngineProblem):
            self.execute(self.preview()['approved_sha256'], send, consent=False)
        with self.assertRaises(EngineProblem):
            self.execute(self.preview()['approved_sha256'], send, destination='https://example.com')
        self.assertEqual(len(calls), 1)

    def test_gates_and_mismatch(self):
        for env in ({**ENV, 'VERCEL_ENV': 'preview'}, {**ENV, 'OFFICE_APPWRITE_STATS_ENDPOINT': 'https://example.com'}, {**ENV, 'OFFICE_APPWRITE_STATS_KEY': ''}):
            self.assertFalse(available(OWNER, env))
        self.assertFalse(available('another', ENV))
        for result in ({**RESULT, 'mean': 8}, {**RESULT, 'llm_calls': False}, {**RESULT, 'n': True}, {**RESULT, 'extra': 'unknown'}):
            with self.assertRaises(EngineProblem):
                self.execute(self.preview()['approved_sha256'], lambda *_: result)

    def test_invalid_inputs(self):
        for v in ([1, True], [1, float('nan')], [1, 10**101], [2], [1.123456789]*9000):
            with self.assertRaises(EngineProblem):
                dispatch(PROJECT, {**REQ, 'parameters': {**REQ['parameters'], 'values': v}}, OWNER, ENV)
