@echo off
chcp 65001 >nul
title AgentVest
cd /d "%~dp0"

where python >nul 2>&1
if %errorlevel% equ 0 (
    python run.py %*
    goto :check_error
)

where python3 >nul 2>&1
if %errorlevel% equ 0 (
    python3 run.py %*
    goto :check_error
)

echo.
echo [错误] 未找到 Python，请安装 Python 3.10+
echo 下载地址: https://www.python.org/downloads/
echo 安装时请勾选 "Add Python to PATH"
echo.
pause
exit /b 1

:check_error
if errorlevel 1 (
    echo.
    echo [提示] 启动过程中出现错误，请查看上方输出
    echo 日志目录: logs\
    echo.
    pause
)
