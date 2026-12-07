"""Single offline asset integrity implementation for build and recovery.

Keep this module inside the standalone Vercel deployment root. Historical
recovery manifests may describe a subset; release builds require exact inventory
and immutable texture names.
"""
import hashlib
import re
from pathlib import PurePosixPath


def path_for(root, name):
    relative = PurePosixPath(name)
    if (not relative.parts or relative.is_absolute() or '..' in relative.parts
            or '\\' in name or any(part.startswith('.') for part in relative.parts)):
        raise ValueError('Invalid asset path: ' + name)
    path = root.joinpath(*relative.parts)
    if (not path.resolve().is_relative_to(root.resolve())
            or any(p.is_symlink() for p in [path, *path.parents]
                   if p.is_relative_to(root))):
        raise ValueError('Asset symlink or path outside root: ' + name)
    return path


def check(path, item, *, immutable_textures=False):
    data = path.read_bytes()
    if immutable_textures and PurePosixPath(item['path']).parts[0] == 'textures':
        if (not re.fullmatch(r'[a-f0-9]{64}\.webp', path.name)
                or hashlib.sha256(data).hexdigest() != path.stem):
            raise ValueError('Immutable texture name is not its SHA256: ' + item['path'])
    if ((item['size'] is not None and len(data) != item['size'])
            or hashlib.sha1(data).hexdigest() != item['sha1']):
        raise ValueError('Asset checksum mismatch: ' + item['path'])


def verify_assets(root, entries, *, exact_inventory=True):
    """Verify manifest entries; never write files or make network requests."""
    if not entries:
        raise ValueError('Empty asset manifest')
    names = [item['path'] for item in entries]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate asset manifest entry')
    paths = [path_for(root, name) for name in names]
    if exact_inventory:
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        if set(names) != actual:
            raise ValueError('Public inventory mismatch: ' + str(sorted(set(names) ^ actual)))
    for path, item in zip(paths, entries):
        check(path, item, immutable_textures=exact_inventory)
    return len(entries)
