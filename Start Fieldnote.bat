@echo off
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Checking Fieldnote dependencies...
"%PY%" -c "import fastapi,uvicorn,agent" 2>nul
if errorlevel 1 (
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
"%PY%" launch.py
if not errorlevel 1 exit /b 0
:failed
echo Startup failed. Keep this message for troubleshooting.
pause
