#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH="${PYTHONPATH:-$(pwd)}"
streamlit run frontend/app.py --server.address "${FRONTEND_HOST:-127.0.0.1}" --server.port "${FRONTEND_PORT:-8501}"
