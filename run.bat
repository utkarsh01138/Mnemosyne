@echo off
cd /d "%~dp0"
echo Starting Project Mnemosyne v2...
.venv\Scripts\python.exe run.py %*
pause
