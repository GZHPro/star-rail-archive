@echo off
chcp 65001 >nul
echo ========================================
echo   崩铁 WIKI 数据更新器 - 正式更新
echo ========================================
echo   将更新 E:\final_complete\data\ 下的数据
echo   旧文件将自动备份到 backup 目录
echo ========================================
echo.
echo 按任意键开始更新，或关闭窗口取消...
pause >nul
cd /d "%~dp0updater\src"
python cli.py --all
echo.
pause
