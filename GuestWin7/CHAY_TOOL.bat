@echo off
chcp 65001 >nul
title KHỞI CHẠY TOOL GIẢI LINK
cd /d "%~dp0"

where pythonw >nul 2>nul
if %ERRORLEVEL% equ 0 (
    start pythonw "111(port50004).pyw" --skip-admin
    exit
)

where python >nul 2>nul
if %ERRORLEVEL% equ 0 (
    start python "111(port50004).pyw" --skip-admin
    exit
)

echo [!] Không tìm thấy Python trên máy tính.
echo [*] Vui lòng cài đặt Python (tích 'Add Python to PATH') trước khi chạy tool!
pause
exit /b 1
