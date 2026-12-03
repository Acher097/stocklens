@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import fastapi, uvicorn" >nul 2>&1
if errorlevel 1 (
  echo 请先执行：python -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo 股语 StockLens 已启动。请在浏览器打开 http://127.0.0.1:8000
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause
