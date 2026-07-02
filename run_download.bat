@echo off
chcp 65001 >nul
echo ============================================================
echo          知网学位论文下载 - 关键词: 校园二手系统
echo ============================================================
echo.
echo 请确保：
echo   1. 已关闭所有Edge浏览器窗口
echo   2. 知网账号已在Edge中登录过
echo.
pause
python cnki_downloader.py 校园二手系统
pause
