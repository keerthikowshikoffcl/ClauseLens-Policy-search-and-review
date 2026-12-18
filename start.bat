@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
echo Open http://127.0.0.1:8103 after the server starts. Press Ctrl+C to stop.
".venv\Scripts\python.exe" serve.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, your internet connection and the error above.
pause
exit /b 1
