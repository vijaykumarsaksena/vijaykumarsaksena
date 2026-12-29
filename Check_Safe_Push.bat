@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

echo ============================================================
echo   BharatAI Pro — Safe Push Security Check (Windows 10)
echo   Rule: Code-on-GitHub, Data-Offline (Max File Size: 25 MB)
echo ============================================================
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Git is not installed or not in PATH.
    pause
    exit /b 1
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Current folder is not a Git repository.
    echo Run this inside D:\BharatAI_Projects\vijaykumarsaksena
    pause
    exit /b 1
)

set "BLOCKED=0"
set "MAX_BYTES=26214400"

echo [1/2] Checking tracked and staged files for blocked extensions...
for /f "delims=" %%F in ('git ls-files --cached --others --exclude-standard') do (
    set "FNAME=%%F"
    set "EXT=%%~xF"
    set "BASE=%%~nxF"

    for %%E in (.db .sqlite .sqlite3 .env .key .pem .enc .db-wal .db-shm) do (
        if /I "!EXT!"=="%%E" (
            echo [BLOCKED-EXT] !FNAME!
            set "BLOCKED=1"
        )
    )
    if /I "!BASE!"==".backup_pass" (
        echo [BLOCKED-SECRET] !FNAME!
        set "BLOCKED=1"
    )
    if /I "!BASE:~0,4!"==".env" (
        echo [BLOCKED-ENV] !FNAME!
        set "BLOCKED=1"
    )

    if exist "%%F" (
        for %%A in ("%%F") do set "FSIZE=%%~zA"
        if !FSIZE! GTR !MAX_BYTES! (
            echo [BLOCKED-SIZE] !FNAME! - !FSIZE! bytes exceeds 25 MB
            set "BLOCKED=1"
        )
    )
)

echo.
if "!BLOCKED!"=="1" (
    echo ============================================================
    echo [FAIL] PUSH BLOCKED! Sensitive or ^>25 MB files detected.
    echo Move data files to ..\bharatai_data\ and verify .gitignore.
    echo ============================================================
    pause
    exit /b 1
)

echo [2/2] Security Check PASSED! Repository is clean for GitHub.
echo.
git status -s
echo.
set /p "DO_PUSH=Kya ab git push karna chahte hain? (Y/N): "
if /I "!DO_PUSH!"=="Y" (
    git push
) else (
    echo Push skipped by user. Safe check complete.
)
pause
exit /b 0
