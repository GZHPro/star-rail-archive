@echo off
chcp 65001 >nul
title 崩铁 WIKI 数据更新器
cd /d "%~dp0updater\src"
echo Python路径:
where python
echo.
python gui.py
pause
