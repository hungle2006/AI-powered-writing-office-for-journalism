"""Assemble existing committed Vercel sources without contacting production.

This verifies the recovery asset baseline, not parity with a newer deployment.
No deployment or UI transformation occurs. Existing output is never overwritten.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source_files(source):
    """Package reviewed repository inputs, never local keys or private outputs."""
    result = subprocess.run(
        ['git', 'ls-files', '-z', '--', str(source.relative_to(ROOT))],
        cwd=ROOT, check=True, capture_output=True,
    )
    files = []
    for name in result.stdout.decode('utf-8').split('\0'):
        if not name:
            continue
        path = ROOT / name
        relative = path.relative_to(source)
        if any(part.startswith('.') and part != '.env.example' for part in relative.parts):
            raise ValueError('Hidden deployment input prohibited: ' + str(relative))
        if any(p.is_symlink() for p in [path, *path.parents] if p.is_relative_to(source)):
            raise ValueError('Source symlink prohibited: ' + str(relative))
        if not path.is_file():
            raise ValueError('Tracked source missing: ' + str(relative))
        files.append((path, relative))
    if not files:
        raise ValueError('No tracked deployment sources')
    return files


def assemble(source, out):
    files = source_files(source)
    out.mkdir(parents=True, exist_ok=False)
    manifest = {}
    try:
        for path, relative in files:
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            data = path.read_bytes()
            target.write_bytes(data)
            manifest[relative.as_posix()] = hashlib.sha256(data).hexdigest()
        (out / 'source-sha256.json').write_text(
            json.dumps(manifest, sort_keys=True, indent=2) + '\n', encoding='utf-8',
        )
    except Exception:
        shutil.rmtree(out)
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    out = Path(args.output).absolute()
    source = ROOT / 'web/vercel-office'
    if out.exists() or out.resolve().is_relative_to(source):
        parser.error('Choose a new output directory outside source')
    subprocess.run([sys.executable, str(ROOT / 'scripts/recover_production_ui.py'), '--verify'],
                   check=True, cwd=ROOT)
    manifest = assemble(source, out)
    print(f'Prepared {len(manifest)} tracked offline inputs with SHA256 manifest. '
          'Production parity and live auth remain release gates.')


if __name__ == '__main__':
    main()
