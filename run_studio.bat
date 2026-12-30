@echo off
cd /d "%~dp0"
python -m src.main
if errorlevel 1 (
    echo.
    echo Application exited with an error. Press any key to close...
    pause >nul
)
