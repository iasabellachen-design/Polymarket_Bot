@echo off
cd /d "D:\Polymarket_Bot"
where python >nul 2>&1 && (python ccc.py) || (where python3 >nul 2>&1 && (python3 ccc.py) || (echo 未找到 python 或 python3，请先安装 Python 并加入 PATH))
pause
