@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
python -B launch.py stop
python -B launch.py stop --business
if errorlevel 1 pause
endlocal
