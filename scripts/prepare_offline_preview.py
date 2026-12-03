"""Assemble existing committed Vercel sources without contacting production.

This verifies the recovery asset baseline, not parity with a newer deployment.
No deployment or UI transformation occurs. Existing output is never overwritten.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    for p in source.rglob('*'):
        if p.is_symlink():
            raise ValueError('Source symlink prohibited')
    shutil.copytree(source, out, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.vercel'))
    print('Prepared offline preview sources. Production parity and live auth remain release gates.')


if __name__ == '__main__':
    main()
