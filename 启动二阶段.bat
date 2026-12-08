@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 请在浏览器访问 http://127.0.0.1:8002
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8002
pause
