@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   ZhiYue - Campus Space Booking System
echo ============================================
echo.
echo Starting server, please wait...
echo.

REM 检查 Python 是否可用
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3 and add it to PATH.
    pause
    exit /b 1
)

REM 检查 Flask 是否安装，没有则自动安装
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo Installing Flask, first run only...
    python -m pip install -r requirements.txt
)

echo.
echo Server starting at http://127.0.0.1:5000
echo Opening browser...
echo.
echo Demo accounts (password: 123456):
echo   20240001  student
echo   T001      venue admin
echo   ADMIN     college admin
echo.
echo Press Ctrl+C in this window to stop the server.
echo ============================================
echo.

start "" http://127.0.0.1:5000
python backend/app.py
pause
