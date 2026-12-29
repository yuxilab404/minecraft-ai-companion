@echo off
setlocal
python "%~dp0smoke.py"
if errorlevel 1 (
    pause
    exit /b 1
)
pause
