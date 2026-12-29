@echo off
chcp 65001 >nul
echo ============================================================
echo   BharatAI Pro — Installing Pre-Commit Guard Hook
echo ============================================================

if not exist ".git" (
    echo [INFO] .git folder not found here. Initializing Git...
    git init
)

if not exist ".git\hooks" mkdir ".git\hooks"
copy /Y "hooks\pre-commit" ".git\hooks\pre-commit" >nul

if errorlevel 1 (
    echo [ERROR] Could not copy pre-commit hook.
    pause
    exit /b 1
)

echo [OK] pre-commit hook installed in .git\hooks\pre-commit
pause
exit /b 0
