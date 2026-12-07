import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    'asset_verification', ROOT / 'web/vercel-office/asset_verification.py')
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)


class AssetVerification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'public'
        self.root.mkdir()

    def write(self, name, data=b'asset'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {'path': name, 'size': len(data), 'sha1': hashlib.sha1(data).hexdigest()}

    def test_exact_inventory(self):
        entry = self.write('app.mjs')
        self.assertEqual(assets.verify_assets(self.root, [entry]), 1)
        self.write('extra.css')
        with self.assertRaisesRegex(ValueError, 'inventory mismatch'):
            assets.verify_assets(self.root, [entry])
        self.assertEqual(assets.verify_assets(self.root, [entry], exact_inventory=False), 1)

    def test_missing_duplicate_and_empty(self):
        entry = self.write('app.mjs')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            assets.verify_assets(self.root, [entry, entry])
        with self.assertRaisesRegex(ValueError, 'Empty'):
            assets.verify_assets(self.root, [])
        (self.root / 'app.mjs').unlink()
        with self.assertRaisesRegex(ValueError, 'inventory mismatch'):
            assets.verify_assets(self.root, [entry])

    def test_changed_bytes_and_historical_unknown_size(self):
        entry = self.write('app.mjs')
        entry['size'] = None
        self.assertEqual(assets.verify_assets(self.root, [entry]), 1)
        (self.root / 'app.mjs').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            assets.verify_assets(self.root, [entry])

    def test_traversal_and_hidden_paths(self):
        for name in ('../secret', '/secret', '.env', 'dir\\secret', '.'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                assets.path_for(self.root, name)

    def test_symlink(self):
        outside = Path(self.temp.name) / 'outside'
        outside.write_bytes(b'asset')
        (self.root / 'app.mjs').symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            assets.path_for(self.root, 'app.mjs')

    def test_immutable_texture(self):
        name = 'textures/' + hashlib.sha256(b'asset').hexdigest() + '.webp'
        entry = self.write(name)
        self.assertEqual(assets.verify_assets(self.root, [entry]), 1)
        wrong = self.write('textures/' + '0' * 64 + '.webp')
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            assets.verify_assets(self.root, [entry, wrong])


if __name__ == '__main__':
    unittest.main()
