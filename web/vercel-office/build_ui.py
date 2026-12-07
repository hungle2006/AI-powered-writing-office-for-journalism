"""Verify committed assets offline. Never hydrate from a running deployment."""
import json
from pathlib import Path

from asset_verification import verify_assets

ROOT = Path(__file__).resolve().parent


def main():
    entries = json.loads((ROOT / 'asset-manifest.json').read_text(encoding='utf-8'))['public_assets']
    count = verify_assets(ROOT / 'public', entries)
    print(f'Verified {count} pinned assets offline; no UI changes or production parity claim.')


if __name__ == '__main__':
    main()
