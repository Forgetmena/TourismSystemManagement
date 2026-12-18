@echo off
cd /d "%~dp0"
if exist "run.exe" (
    run.exe --deepseek
) else (
    python app.py --deepseek
)
if errorlevel 1 pause
