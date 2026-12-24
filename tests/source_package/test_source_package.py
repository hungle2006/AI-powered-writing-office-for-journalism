import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


package = load('prepare_offline_preview')
audit = load('audit_production_source').audit


class SourcePackage(unittest.TestCase):
    def test_private_and_generated_files_are_not_packaged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'web/vercel-office'
            source.mkdir(parents=True)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (source / 'app.py').write_text('print("office")\n')
            subprocess.run(['git', '-C', str(root), 'add', 'web'], check=True)
            (source / '.env').write_text('PRIVATE_KEY=do-not-package', encoding="utf-8")
            (source / 'evidence.json').write_text('private research', encoding="utf-8")
            (source / 'generated.pyc').write_bytes(b'cache')
            out = root / 'output'
            with patch.object(package, 'ROOT', root):
                manifest = package.assemble(source, out)
            self.assertEqual(set(manifest), {'app.py'})
            self.assertEqual({p.name for p in out.iterdir()}, {'app.py', 'source-sha256.json'})
            self.assertEqual(manifest['app.py'], hashlib.sha256((source / 'app.py').read_bytes()).hexdigest())

    def test_tracked_symlink_is_rejected_before_output_created(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'web/vercel-office'
            source.mkdir(parents=True)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / 'secret').write_text('private', encoding="utf-8")
            (source / 'leak.py').symlink_to(root / 'secret')
            subprocess.run(['git', '-C', str(root), 'add', 'web'], check=True)
            with patch.object(package, 'ROOT', root), self.assertRaises(ValueError):
                package.assemble(source, root / 'output')
            self.assertFalse((root / 'output').exists())

    def test_inventory_does_not_confuse_lambdas_with_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'entry.py').write_bytes(b'canonical')
            baseline = {'production': {'source_inventory': [
                {'path': 'src/entry.py', 'uid': hashlib.sha1(b'canonical').hexdigest()},
                {'path': 'src/missing.py', 'uid': '0' * 40},
                {'path': 'out/api/cloud', 'uid': 'lambda-id'},
            ]}}
            result = audit(root, baseline)
            self.assertEqual(result['identical'], ['entry.py'])
            self.assertEqual(result['missing'], ['missing.py'])
            self.assertFalse(result['source_equal'])


if __name__ == '__main__':
    unittest.main()
