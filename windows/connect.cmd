@echo off
setlocal
python -I "%~dp0client.py" connect
if errorlevel 1 (
    if not defined COMPANION_SMOKE pause
    exit /b 1
)
exit /b 0
