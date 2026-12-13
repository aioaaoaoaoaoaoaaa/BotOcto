@echo off
chcp 65001 >nul
title TOOL GIAI LINK CRYPTOLINK (CONSOLE - KHONG GUI)
cd /d "%~dp0"

where python >nul 2>nul
if %ERRORLEVEL% equ 0 (
    python "chay_ngam_console.py"
    pause
    exit /b 0
)

where py >nul 2>nul
if %ERRORLEVEL% equ 0 (
    py -3 "chay_ngam_console.py"
    pause
    exit /b 0
)

echo [!] Khong tim thay Python tren he thong.
pause
exit /b 1
