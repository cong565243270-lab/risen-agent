@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "FREIGHT_QA_NAME=risen-qa"
python -B launch.py --smoke --no-model
if errorlevel 1 pause
endlocal
