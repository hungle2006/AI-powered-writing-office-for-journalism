#!/usr/bin/env bash
# Isolated development dependencies only. Never deploy or load production secrets.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 -c 'import sys; assert sys.version_info[:2] == (3, 12), "Python 3.12 is required"'
node -e 'if (Number(process.versions.node.split(".")[0]) !== 24) throw new Error("Node.js 24 is required")'

python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check \
  -r services/local_engine/requirements.txt \
  -r web/vercel-office/requirements.txt \
  -r services/ai/requirements.txt
npm ci --ignore-scripts --no-audit --no-fund

echo "Office development dependencies installed. Activate with: source .venv/bin/activate"
