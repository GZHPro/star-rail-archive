@echo off
chcp 65001 >nul
echo ========================================
echo   崩铁 WIKI 数据更新器 - 测试模式
echo ========================================
echo   输出到 data_test 目录，不碰原数据
echo ========================================
echo.
cd /d "%~dp0updater\src"
python cli.py --test --all
echo.
pause
