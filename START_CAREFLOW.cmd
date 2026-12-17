@echo off
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\spyder-6\envs\spyder-runtime\python.exe"
if exist "%PY%" (
    "%PY%" app.py
) else (
    echo Spyder Python was not found. Trying the Windows Python launcher.
    py app.py
)
pause
