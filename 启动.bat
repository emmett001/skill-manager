@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Skill Manager

:: Find Python
set PYTHON=
for %%p in (python3 python python3.11 python3.12 python3.10 python3.13) do (
    where %%p >nul 2>nul
    if !errorlevel!==0 (
        %%p --version >nul 2>&1
        if !errorlevel!==0 set PYTHON=%%p && goto :found
    )
)

echo [ERROR] Python not found. Install Python 3.11+ first: https://python.org
pause
exit /b 1

:found
echo Python: %PYTHON%

:: Install dependencies if needed
%PYTHON% -c "import webview" 2>nul
if %errorlevel% neq 0 (
    echo Installing dependencies...
    %PYTHON% -m pip install -r "%~dp0requirements.txt" -q
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
    echo Done.
)

:: Launch
start "" %PYTHON% "%~dp0main.pyw"
