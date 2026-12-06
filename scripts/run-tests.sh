#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=== Backend (pytest) ==="
cd "$ROOT/backend"
if [[ ! -x .venv/bin/pytest ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements-dev.txt
fi
.venv/bin/pytest -q

echo ""
echo "=== Frontend (vitest) ==="
cd "$ROOT/frontend"
if [[ ! -d node_modules/vitest ]]; then
  npm install
fi
npm test

echo ""
echo "All tests passed."