@echo off
setlocal
set "MAGMATE_DATA_DIR=%LOCALAPPDATA%\MagMate-Demo-1.18"
if not exist "%~dp0MagMate-Windows-1.36.exe" (
    echo Lege MagMate-Windows-1.36.exe neben diese Datei.
    pause
    exit /b 1
)
start "" "%~dp0MagMate-Windows-1.36.exe"
