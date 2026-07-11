@echo off
chcp 65001 >nul
title 星穹铁道剧情档案室 — 一键部署

cd /d "%~dp0"

echo ╔══════════════════════════════════════════════╗
echo ║  ★ 星穹铁道剧情档案室 — 一键部署            ║
echo ║  FastAPI + HTMX + Jinja2 · v3.0              ║
echo ╚══════════════════════════════════════════════╝
echo.

REM ===== 1. 检查 Python =====
echo [1/4] 检查 Python 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [错误] 未找到 Python！
    echo.
    echo 请安装 Python 3.10+：
    echo   https://www.python.org/downloads/
    echo.
    echo 安装时请勾选 "Add Python to PATH"
    echo.
    pause
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo   ✓ Python %PYVER%

REM ===== 2. 创建虚拟环境 =====
echo.
echo [2/4] 创建虚拟环境...
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    echo   ✓ 虚拟环境已创建
) else (
    echo   ✓ 虚拟环境已存在
)

REM ===== 3. 安装依赖 =====
echo.
echo [3/4] 安装依赖...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip -q
pip install -r requirements.txt -q
if errorlevel 1 (
    echo.
    echo [错误] 依赖安装失败！
    echo 请检查网络连接后重试。
    echo.
    pause
    exit /b 1
)
echo   ✓ 依赖安装完成

REM ===== 4. 启动服务器 =====
echo.
echo [4/4] 启动服务器...
echo.
echo ══════════════════════════════════════════════
echo   端口: 8615
echo   访问: http://localhost:8615
echo   按 Ctrl+C 停止
echo ══════════════════════════════════════════════
echo.

REM 启动浏览器
start "" http://localhost:8615

REM 启动服务器
python -Xutf8 -m uvicorn web.server:app --host 127.0.0.1 --port 8615

pause
