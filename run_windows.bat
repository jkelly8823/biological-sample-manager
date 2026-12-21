@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    python run.py %*
) else (
    py -3 run.py %*
)

set "exit_code=%errorlevel%"
if not "%exit_code%"=="0" (
    echo.
    echo Biological Sample Manager stopped with exit code %exit_code%.
    pause
)
exit /b %exit_code%
