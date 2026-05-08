@echo off
chcp 65001
cd /d %~dp0
python -m pip install -r requirements.txt
streamlit run app.py
pause
