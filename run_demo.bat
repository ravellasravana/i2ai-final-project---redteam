@echo off
cd /d "%~dp0"
pip install -q -r requirements.txt
start "" /b python mock_site\server.py
python -m streamlit run app.py
