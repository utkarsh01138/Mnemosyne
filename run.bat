@echo off
setlocal
cd /d "%~dp0"

if "%1"=="setup" goto do_setup
if "%1"=="install" goto do_setup

:: Check Python binary (virtualenv or global)
if exist "venv\Scripts\python.exe" (
    set "PYTHON_EXE=venv\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)

echo Starting Project Mnemosyne v2...
%PYTHON_EXE% run.py %*
goto end

:do_setup
if exist "venv\Scripts\python.exe" (
    set "PYTHON_EXE=venv\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)
%PYTHON_EXE% setup.py
goto end

:end
if errorlevel 1 pause
