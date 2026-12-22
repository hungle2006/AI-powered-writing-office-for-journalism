import json
import unittest
from types import SimpleNamespace

from main import SCHEMA, calculate, main


def request(body, method='POST', path='/'):
    req = SimpleNamespace(method=method, path=path, body_text=body)
    res = SimpleNamespace(json=lambda payload, status: (status, payload))
    return main(SimpleNamespace(req=req, res=res))


class StatisticsWorkerTests(unittest.TestCase):
    def test_descriptive(self):
        data = dict(schema=SCHEMA, method='descriptive', values=[2, 4, 6], include_variance=True)
        status, result = request(json.dumps(data))
        self.assertEqual(status, 200)
        for key, value in dict(mean=4, median=4, sample_sd=2, sample_variance=4, llm_calls=0, ai_tokens=0).items():
            self.assertEqual(result[key], value)

    def test_default_omits_variance(self):
        result = calculate(dict(schema=SCHEMA, method='descriptive', values=[0, 1]))
        self.assertNotIn('sample_variance', result)

    def test_invalid_data(self):
        base = dict(schema=SCHEMA, method='descriptive', values=[2, 4])
        for change in ({'values': [True, 4]}, {'values': [2, float('inf')]}, {'values': [1]}, {'values': [1e101, 2]}, {'include_variance': 'yes'}, {'extra': 0}, {'method': 'regression'}):
            with self.subTest(change=change):
                self.assertEqual(request(json.dumps(base | change)), (400, {'error': 'Invalid statistics request'}))

    def test_request_boundaries(self):
        self.assertEqual(request('{}', 'GET')[0], 405)
        self.assertEqual(request('{}', path='/other')[0], 405)
        for body in ('{' , '{"schema":1,"schema":2}', ' '*20001):
            self.assertEqual(request(body)[0], 400)
