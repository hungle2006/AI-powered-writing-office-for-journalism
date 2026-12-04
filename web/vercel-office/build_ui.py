"""Verify committed assets offline. Never hydrate from a running deployment.

The historical network-based build remains archived in production-maintenance.
This entrypoint preserves existing public bytes and works in a standalone package.
"""
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent


def main():
    public = ROOT / 'public'
    assets = json.loads((ROOT / 'asset-manifest.json').read_text(encoding='utf-8'))['public_assets']
    if not assets:
        raise ValueError('Empty asset manifest')
    names = [item["path"] for item in assets]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate asset manifest entry")
    actual = {p.relative_to(public).as_posix() for p in public.rglob("*") if p.is_file()}
    if set(names) != actual:
        raise ValueError("Public inventory mismatch: " + str(sorted(set(names) ^ actual)))
    for item in assets:
        relative = PurePosixPath(item['path'])
        if (relative.is_absolute() or '..' in relative.parts or '\\' in item['path']
                or any(p.startswith('.') for p in relative.parts)):
            raise ValueError('Invalid asset path')
        path = public.joinpath(*relative.parts)
        if (not path.resolve().is_relative_to(public.resolve())
                or any(p.is_symlink() for p in [path, *path.parents] if p.is_relative_to(public))):
            raise ValueError('Asset symlink prohibited')
        data = path.read_bytes()
        if relative.parts[0] == 'textures' and (not re.fullmatch(r'[a-f0-9]{64}\.webp', path.name) or hashlib.sha256(data).hexdigest() != path.stem):
            raise ValueError('Immutable texture name is not its SHA256: ' + item['path'])
        if ((item['size'] is not None and len(data) != item['size'])
                or hashlib.sha1(data).hexdigest() != item['sha1']):
            raise ValueError('Asset checksum mismatch: ' + item['path'])
    print(f'Verified {len(assets)} pinned assets offline; no UI changes or production parity claim.')


if __name__ == '__main__':
    main()
