import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from services.local_engine.files import FolderGrant, Denied, csv_evidence


@unittest.skipUnless(os.name == 'posix', 'POSIX implementation; Windows gate remains blocked')
class FilesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'source'
        self.root.mkdir()
        self.raw = b'epoch,precision,split\n1,0.8,validation\n2,0.9,validation\n3,,validation\n'
        (self.root / 'results.csv').write_bytes(self.raw)
        self.grant = FolderGrant(self.root)
        self.addCleanup(self.grant.close)

    def test_known_metrics_and_provenance(self):
        r = csv_evidence(self.grant, 'results.csv', split='validation')
        metric = r['facts'][1]
        self.assertEqual(metric['mean'], '0.85')
        self.assertEqual(metric['missing'], 1)
        self.assertEqual(metric['min'], '0.8')
        self.assertEqual(metric['max'], '0.9')
        self.assertEqual(metric['sha256'], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(metric['location'], {'csv_record_start': 2, 'csv_record_end': 4})
        self.assertEqual(metric['split'], 'validation')
        self.assertEqual(r['status'], 'waiting_approval')
        self.assertFalse(r['network_used'])
        self.assertIsNone(r['facts'][2]['mean'])
        self.assertEqual(self.grant.read('results.csv'), self.raw)

    def test_decimal_representation_ties_and_missing_cells(self):
        raw = ('zero,ties,minmax,mixed,empty,exponents\n'
               '" -0.00 ",1.00,2,5,,1e+30\n'
               '0,1.0,-2.00,"text, with comma"," ",1e-30\n'
               '+0.000,1,-2.0,,,-1e+30\n'
               '0.0,1.000,2.00,"line\nwrap",,0\n').encode('utf-8-sig')
        (self.root / 'edge.csv').write_bytes(raw)
        facts = csv_evidence(self.grant, 'edge.csv', split='test')['facts']
        observed = [(x['min'], x['max'], x['numeric_count'], x['missing'],
                     x['non_numeric']) for x in facts]
        self.assertEqual(observed, [
            ('-0.00', '-0.00', 4, 0, 0),
            ('1.00', '1.00', 4, 0, 0),
            ('-2.00', '2', 4, 0, 0),
            (None, None, 1, 1, 2),
            (None, None, 0, 4, 0),
            ('-1E+30', '1E+30', 4, 0, 0),
        ])
        self.assertEqual([x['mean'] for x in facts],
                         ['0.000', '1.000', '0.00', None, None, '2.5E-31'])
        self.assertTrue(all(x['location'] == {'csv_record_start': 2,
                                             'csv_record_end': 5} for x in facts))
        self.assertTrue(all(x['sha256'] == hashlib.sha256(raw).hexdigest() for x in facts))

    def test_decimal_limits_exactly(self):
        for value in ('sNaN', '+Infinity', '-Infinity', '1e-31',
                      '1e+31', '1234567890123456789012345678901'):
            with self.subTest(value=value), self.assertRaises(Denied):
                (self.root / 'bad.csv').write_text('value\n' + value + '\n', encoding="utf-8")
                csv_evidence(self.grant, 'bad.csv', split='test')
        (self.root / 'edge.csv').write_text('value\n123456789012345678901234567890\n', encoding="utf-8")
        facts = csv_evidence(self.grant, 'edge.csv', split='test')['facts']
        self.assertEqual(facts[0]['mean'], '123456789012345678901234567890')

    def test_split_changes_evidence_identity(self):
        a = csv_evidence(self.grant, 'results.csv', split='test')
        b = csv_evidence(self.grant, 'results.csv', split='training')
        self.assertNotEqual(a['facts'][0]['id'], b['facts'][0]['id'])

    def test_traversal_sensitive_and_unsupported(self):
        for name in ('../outside.txt', '/etc/passwd', 'C:/file.txt', 'a\\b.txt',
                     '.env', 'folder/../x.txt', 'a//b.txt', 'a/./b.txt',
                     'credentials.json', 'api-token.txt', 'model.pkl', 'archive.zip'):
            with self.subTest(name=name), self.assertRaises((Denied, OSError)):
                self.grant.read(name)

    def test_symlink_and_hardlink_denied(self):
        outside = self.base / 'outside.txt'
        outside.write_text('private', encoding="utf-8")
        (self.root / 'link.txt').symlink_to(outside)
        (self.root / 'dir').symlink_to(self.base, target_is_directory=True)
        os.link(outside, self.root / 'hard.txt')
        for name in ('link.txt', 'dir/outside.txt', 'hard.txt'):
            with self.subTest(name=name), self.assertRaises((Denied, OSError)):
                self.grant.read(name)

    def test_grant_symlink_denied(self):
        alias = self.base / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OSError):
            FolderGrant(alias)

    def test_revoke(self):
        self.grant.close()
        with self.assertRaises(Denied):
            self.grant.read('results.csv')

    def test_pin_directory_against_replacement(self):
        self.root.rename(self.base / 'original')
        self.root.symlink_to(self.base, target_is_directory=True)
        self.assertEqual(self.grant.read('results.csv'), self.raw)

    def test_limits_binary_and_nonfinite(self):
        (self.root / 'big.txt').write_bytes(b'a' * 100)
        with FolderGrant(self.root, max_bytes=50) as small, self.assertRaises(Denied):
            small.read('big.txt')
        (self.root / 'binary.txt').write_bytes(b'abc\x00def')
        with self.assertRaises(Denied):
            self.grant.read('binary.txt')
        for content in ('a\nNaN\n', 'a\nInfinity\n', 'a\n1e9999\n', 'a,a\n1,2\n', 'a,b\n1\n'):
            (self.root / 'bad.csv').write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaises(Denied):
                csv_evidence(self.grant, 'bad.csv', split='test')

    def test_inventory_budget_and_secret_filter(self):
        (self.root / '.env').write_text('never read', encoding="utf-8")
        (self.root / 'secrets.json').write_text('never read', encoding="utf-8")
        (self.root / 'results.py').write_text('raise RuntimeError("must not execute")')
        self.assertEqual([x['path'] for x in self.grant.scan()], ['results.csv', 'results.py'])
        with self.assertRaises(Denied):
            self.grant.scan(limit=1)
        self.assertIn(b'RuntimeError', self.grant.read('results.py'))

    def test_cli_exports_real_json_without_overwrite(self):
        output = self.base / 'evidence.json'
        cmd = [sys.executable, '-m', 'services.local_engine', '--folder', str(self.root),
               '--csv', 'results.csv', '--split', 'validation', '--output', str(output)]
        first = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(json.loads(output.read_text(encoding="utf-8"))['facts'][1]['mean'], '0.85')
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual((self.root / 'results.csv').read_bytes(), self.raw)
        cmd[-1] = str(self.root / 'evidence.json')
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
