@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo This setup replaces all local demo passwords and the internal MCP token.
".venv\Scripts\python.exe" configure.py --gemini --rotate
if errorlevel 1 goto fail
call START.bat
exit /b
:fail
echo Setup failed. Read the message above.
pause
