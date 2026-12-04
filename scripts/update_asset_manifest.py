"""Explicit authoring step: pin reviewed tracked public inputs, never run at build time."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'web/vercel-office/public'


def main():
    names = subprocess.check_output(['git', 'ls-files', '-z', '--', 'web/vercel-office/public'], cwd=ROOT).decode().split('\0')
    rows = []
    for name in names:
        if not name:
            continue
        path = ROOT / name
        if (not path.is_file() or path.is_symlink()
                or not path.resolve().is_relative_to(PUBLIC.resolve())):
            raise ValueError('Only reviewed regular public files may be pinned')
        data = path.read_bytes()
        rows.append({'path': path.relative_to(PUBLIC).as_posix(), 'size': len(data),
                     'sha1': hashlib.sha1(data).hexdigest()})
    if not rows:
        raise ValueError('Empty public source inventory')
    manifest = {'scope': 'Unified reviewed release inputs; historical Production manifest remains in docs/hybrid/production-baseline.json',
                'public_assets': rows}
    (PUBLIC.parent / 'asset-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Pinned {len(rows)} reviewed tracked public files')


if __name__ == '__main__':
    main()
