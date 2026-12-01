#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi
if [[ "${1:-}" == notebook ]]; then
  exec .venv/bin/python -m jupyterlab code/run_project.ipynb
fi
exec .venv/bin/python code/pipeline.py "$@"
