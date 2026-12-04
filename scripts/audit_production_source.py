"""Compare pinned Vercel inventory with Git inputs; never print file contents."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def audit(root, baseline):
    entries = baseline.get('source_tree')
    if entries is None:
        entries = baseline['production']['source_inventory']
    result = {'identical': [], 'missing': [], 'different': [], 'unverifiable': []}
    for item in entries:
        name = item['path']
        if name.startswith('out/'):
            continue  # Compiled lambdas have no source-content SHA1.
        if name.startswith('src/'):
            name = name[4:]
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or '\\' in name:
            raise ValueError('Invalid source inventory path')
        path = root.joinpath(*relative.parts)
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
            raise ValueError('Source inventory escapes repository')
        expected = item.get('sha1', item.get('uid', ''))
        if len(expected) != 40 or any(c not in '0123456789abcdef' for c in expected):
            result['unverifiable'].append(name)
        elif not path.is_file():
            result['missing'].append(name)
        elif hashlib.sha1(path.read_bytes()).hexdigest() == expected:
            result['identical'].append(name)
        else:
            result['different'].append(name)
    result['source_equal'] = not any(result[k] for k in ('missing', 'different', 'unverifiable'))
    result['scope'] = 'Reported source entries only; full production parity remains unverified'
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline', type=Path, default=ROOT / 'docs/hybrid/production-baseline.json')
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    result = audit(ROOT, json.loads(args.baseline.read_text(encoding='utf-8')))
    print(json.dumps(result, indent=2))
    return int(args.strict and not result['source_equal'])


if __name__ == '__main__':
    raise SystemExit(main())
