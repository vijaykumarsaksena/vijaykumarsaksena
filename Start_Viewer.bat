@echo off
chcp 65001 >nul
echo ============================================================
echo   BharatAI Pro — Starting Local Offline Viewer (127.0.0.1)
echo ============================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    pause
    exit /b 1
)

python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Flask not found. Installing flask...
    pip install flask
)

start "" "http://127.0.0.1:5000"
python viewer_app.py
pause
