"""Explicit folder permission via CLI. Output is separate, exclusive, and local."""
import argparse
import json
import os
from pathlib import Path
from .files import FolderGrant, csv_evidence
from .documents import extract


def main():
    parser = argparse.ArgumentParser(description='Read-only local evidence engine; never sends data')
    parser.add_argument('--folder', required=True, help='Explicit grant to this folder for this invocation')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--csv', help='Relative CSV path')
    group.add_argument('--document', help='Relative DOCX, XLSX or PDF path')
    parser.add_argument('--split', choices=('training', 'validation', 'test', 'unspecified'), default='unspecified')
    parser.add_argument('--output', required=True, help='New JSON file outside the granted folder')
    args = parser.parse_args()
    root = Path(args.folder).absolute()
    out = Path(args.output).absolute()
    if out.resolve().is_relative_to(root.resolve()):
        parser.error('Output must be outside the source folder')
    # Reuse the same no-follow ancestor opening policy for the existing output parent.
    with FolderGrant(out.parent) as destination, FolderGrant(root) as source:
        result = (csv_evidence(source, args.csv, split=args.split) if args.csv else
                  extract(source, args.document) if args.document else
                  {'schema': 'office.inventory.v1', 'network_used': False, 'files': source.scan()})
        fd = os.open(out.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=destination.fd)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
        except BaseException:
            os.unlink(out.name, dir_fd=destination.fd)
            raise
    print('Saved local JSON; no network used; human review required')


if __name__ == '__main__':
    main()
