@echo off
chcp 65001 >nul
title CAI DAT MOI TRUONG - CRYPTOLINK ENTERPRISE
color 0B
cd /d "%~dp0"

echo ===============================================================================
echo        🛠️  TIEN TRINH CAI DAT MOI TRUONG CRYPTOLINK ENTERPRISE
echo ===============================================================================
echo.
echo [*] Dang kiem tra Python tren may tinh...
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [!] LOI: May tinh chua cai dat Python hoac chua tich "Add Python to PATH"!
    echo [*] Vui long cai dat Python 3.10 tro len va thu lai.
    echo.
    pause
    exit /b 1
)

echo [✓] Python da san sang.
echo.
echo [*] Dang cai dat cac thu vien can thiet qua requirements.txt...
python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt"

echo.
echo [*] Dang cai dat Chromium cho engine browser...
python -m patchright install chromium 2>nul || python -m playwright install chromium

echo.
echo ===============================================================================
echo  🎉 [HOAN TAT] CAI DAT MOI TRUONG THANH CONG!
echo  👉 Ban co the click dup vao "CHAY_TOOL.bat" de bat dau su dung.
echo ===============================================================================
echo.
pause
