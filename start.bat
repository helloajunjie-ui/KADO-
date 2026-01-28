@echo off
chcp 65001 >nul
title KADO壁纸聚合系统

echo.
echo 🎯 KADO壁纸聚合系统
echo ==================================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到Python，请先安装Python 3.7+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo ✅ Python环境检查通过
echo.

REM 检查是否在正确目录
if not exist "web_app.py" (
    echo ❌ 请在work15目录中运行此脚本
    pause
    exit /b 1
)

echo 🚀 启动系统中...
echo 📱 启动后请访问: http://127.0.0.1:5000
echo ⏹️  按 Ctrl+C 停止服务
echo ==================================================
echo.

REM 启动系统
python start.py

pause