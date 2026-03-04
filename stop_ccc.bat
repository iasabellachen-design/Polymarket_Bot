@echo off
echo 正在终止 Python 进程...
taskkill /F /IM python.exe 2>nul
taskkill /F /IM pythonw.exe 2>nul
echo.
echo 清理完成！
pause
