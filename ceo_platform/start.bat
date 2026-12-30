@echo off
rem Opens the demo platform in the browser. First start: sets it up.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto :failed
)
".venv\Scripts\python.exe" -c "import streamlit, xlwt, lxml, anthropic" 2>nul || (
    if exist "..\corp-ca-bundle.pem" (
        ".venv\Scripts\python.exe" -m pip install --cert "..\corp-ca-bundle.pem" -r requirements.txt || goto :failed
    ) else (
        ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
    )
)
".venv\Scripts\python.exe" -m streamlit run app.py
exit /b
:failed
echo Setup failed. See README.md, section "Start".
pause
exit /b 1
