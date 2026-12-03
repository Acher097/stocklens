from pathlib import Path
import re
import os
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .data import STOCKS, snapshot

app = FastAPI(title="股语 StockLens API", version="1.0.0", description="课程大作业第一阶段：股票查询闭环。所有行情和资讯均为 Mock。")
origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "mock", "service": "stocklens"}


@app.get("/api/stocks")
def stocks():
    return {"items": [{k: s[k] for k in ("code", "name", "market", "sector")} for s in STOCKS], "mode": "mock"}


@app.get("/api/stocks/{code}")
def stock(code: str, response: Response, period: int = Query(30)):
    code = code.strip().upper()
    if not re.fullmatch(r"\d{6}(?:\.(?:SH|SZ))?", code):
        raise HTTPException(422, "请输入六位股票代码，例如 600519 或 600519.SH。")
    if period not in (7, 30, 90):
        raise HTTPException(422, "时间范围仅支持 7、30、90 个样本日。")
    number, _, market = code.partition(".")
    result = next((s for s in STOCKS if s["code"] == number and (not market or s["market"] == market)), None)
    if result is None:
        raise HTTPException(404, "当前演示暂不支持此代码，请从五只示例股票中选择。")
    response.headers["Cache-Control"] = "no-store"
    return snapshot(result, period)


# API and frontend are independent directories. Hosting under one origin avoids
# extra deployment services; frontend also supports a separate API base URL.
frontend = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
