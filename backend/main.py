import json
import os
import threading
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .market import market, NoBars
from .collector import normalize_query, fetch_news
from .storage import save_batch, get_batch, export_all, recent_batches

app = FastAPI(title='StockLens 第三阶段 · A 股行情与资讯', version='3.0.0')
app.add_middleware(GZipMiddleware, minimum_size=1500)
lock = threading.Lock()


class CollectRequest(BaseModel):
    query: str = Field(min_length=1, max_length=60)
    pages: int = Field(default=2, ge=1, le=3)


@app.get('/api/health')
def health():
    return {'status': 'ok', 'version': '3.0.0', 'mode': 'daily-and-news', 'market': 'sina-tencent', 'storage': 'sqlite',
            'storage_persistent': os.getenv('STOCKLENS_STORAGE_MODE', 'ephemeral' if os.getenv('RENDER') == 'true' else 'local') != 'ephemeral',
            'source': 'eastmoney-search'}


@app.get('/api/market/{code}')
def daily(code: str, refresh: bool = False, summary: bool = False):
    """获取不复权日线与后端计算的特征。summary 只返回最近 20 个交易日。"""
    try:
        result = market(code, refresh)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except NoBars as exc:
        raise HTTPException(404, '未找到该股票的日线记录，请检查代码。') from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    if summary:
        return {**result, 'rows': result['rows'][-20:]}
    return result


@app.post('/api/collect')
def collect(body: CollectRequest):
    try:
        query, keyword = normalize_query(body.query)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if not lock.acquire(blocking=False):
        raise HTTPException(429, '已有采集任务进行中，请稍后重试。')
    try:
        responses, items = fetch_news(keyword, body.pages)
        return save_batch(query, keyword, responses, items)
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    finally:
        lock.release()


@app.get('/api/batches')
def batches():
    return {'items': recent_batches()}


@app.get('/api/documents')
def documents(batch_id: int | None = Query(default=None, ge=1)):
    batch = get_batch(batch_id)
    if not batch:
        if batch_id is not None:
            raise HTTPException(404, '找不到此批次。')
        return {'documents': [], 'received': 0}
    return batch


@app.get('/api/export/{batch_id}')
def export(batch_id: int):
    data = export_all(batch_id)
    if not data:
        raise HTTPException(404, '找不到此批次。')
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type='application/json',
                    headers={'Content-Disposition': f'attachment; filename="stocklens_batch_{batch_id}.json"'})


app.mount('/', StaticFiles(directory=Path(__file__).resolve().parent.parent / 'frontend', html=True), name='frontend')
