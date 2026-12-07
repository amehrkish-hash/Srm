@echo off
setlocal
cd /d %~dp0
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-demo.txt
if not exist .env copy .env.example .env
set LLM_PROVIDER=demo
set SRM_DEMO_MODE=true
streamlit run app\dashboard\main_dashboard.py
