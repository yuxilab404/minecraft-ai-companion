@echo off
setlocal
python -I "%~dp0client.py" check
if errorlevel 1 (
    if not defined COMPANION_SMOKE pause
    exit /b 1
)
if not defined COMPANION_SMOKE pause
exit /b 0
