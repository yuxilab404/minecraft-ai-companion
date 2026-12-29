@echo off
setlocal
python -I -X utf8 "%~dp0install.py"
set result=%errorlevel%
if not defined COMPANION_SMOKE pause
exit /b %result%
