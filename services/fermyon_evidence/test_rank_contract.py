import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web' / 'vercel-office'))
from rank_contract import SCHEMA, rank_payload
from scientific_knowledge import POLICY, retrieve_passages


class RankContractTest(unittest.TestCase):
    def test_exact_parity(self):
        source = {'source_id': 's1', 'title': 'Tree canopy', 'text': 'Tree canopy increased by 5 percent.'}
        p = {'schema': SCHEMA, 'query': 'tree canopy increased', 'sources': [source]}
        output = json.loads(rank_payload(json.dumps(p).encode()))
        self.assertEqual(output['policy'], POLICY)
        self.assertEqual(output['hits'], retrieve_passages([tuple(source.values())], p['query']))
        self.assertEqual((output['llm_calls'], output['ai_tokens']), (0, 0))

    def test_invalid_payloads(self):
        for raw in (b'{}', b'{} '*100000, b'{"schema":1,"schema":2}', b'null', b'\xff'):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                rank_payload(raw)
