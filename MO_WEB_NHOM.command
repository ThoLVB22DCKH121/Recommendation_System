#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import psycopg,torch,fastapi,uvicorn,pyarrow' >/dev/null 2>&1; then
  .venv/bin/python -m pip install --cache-dir .cache/pip -r backend/requirements.txt
fi
if [ ! -d frontend/node_modules ]; then
  npm --prefix frontend --cache "$PWD/.cache/npm" ci --no-audit --no-fund
fi
if .venv/bin/python - <<'PY'
from pathlib import Path
index=Path('frontend/dist/index.html')
inputs=[*Path('frontend/src').rglob('*'),Path('frontend/package-lock.json')]
raise SystemExit(0 if not index.exists() or any(p.is_file() and p.stat().st_mtime>index.stat().st_mtime for p in inputs) else 1)
PY
then npm --prefix frontend --cache "$PWD/.cache/npm" run build; fi
exec .venv/bin/python run_local.py "$@"
