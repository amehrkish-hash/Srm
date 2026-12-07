#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-demo.txt
if [[ ! -f .env ]]; then cp .env.example .env; fi
export LLM_PROVIDER=demo
export SRM_DEMO_MODE=true
streamlit run app/dashboard/main_dashboard.py
