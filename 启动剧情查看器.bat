@echo off
chcp 65001 >nul
title 星穹铁道剧情查看器 (FastAPI版)

cd /d "%~dp0"

echo ================================================
echo   ★ 星穹铁道剧情查看器 (FastAPI + HTMX) v3.0
echo ================================================
echo   端口: 8615
echo   访问: http://localhost:8615
echo.

REM 优先使用虚拟环境
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
) else (
    echo   [提示] 未找到虚拟环境，使用系统 Python
    echo   首次使用请运行「一键部署.bat」
    echo.
)

echo   启动中...
start "" http://localhost:8615
python -Xutf8 -m uvicorn web.server:app --host 127.0.0.1 --port 8615

pause
