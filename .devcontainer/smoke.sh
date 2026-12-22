#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source .venv/bin/activate
python web/vercel-office/build_ui.py
node --test web/vercel-office/test_graphify_web.mjs
python -m unittest discover -s tests/source_package
npm test
python .devcontainer/preview_smoke.py
