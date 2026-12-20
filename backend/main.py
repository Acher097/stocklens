import json
import os
import threading
from pathlib import Path
from typing import Literal
from datetime import datetime, timezone
from .analysis import analyze, sample
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .market import market, NoBars, symbol_for
from .collector import normalize_query, fetch_news
from .storage import save_batch, get_batch, export_all, recent_batches

app = FastAPI(title='StockLens 第四阶段 · 场内外综合分析', version='4.0.0')
app.add_middleware(GZipMiddleware, minimum_size=1500)
lock = threading.Lock()


class CollectRequest(BaseModel):
    query: str = Field(min_length=1, max_length=60)
    pages: int = Field(default=2, ge=1, le=3)


@app.get('/api/health')
def health():
    return {'status': 'ok', 'version': '4.0.0', 'mode': 'market-news-analysis', 'market': 'sina-tencent', 'storage': 'sqlite',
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


class AnalysisRequest(BaseModel):
    code: str = Field(min_length=6, max_length=12)
    mode: Literal['sample', 'online', 'batch'] = 'online'
    batch_id: int | None = Field(default=None, ge=1)
    pages: int = Field(default=3, ge=1, le=10)


@app.get('/api/analysis/sample')
def example():
    """离线复算报告样本，保留每篇新闻的分组依据。"""
    return sample('600519')


@app.post('/api/analysis')
def synthesis(body: AnalysisRequest):
    """按样本、在线检索或二阶段入库批次生成同一结构的分析。"""
    try:
        code = symbol_for(body.code)[2:]
        if body.mode == 'sample':
            return sample(code)
        batch = None
        if body.mode == 'batch':
            if not body.batch_id:
                raise ValueError('请先选择一个新闻批次。')
            batch = export_all(body.batch_id)
            if not batch:
                raise HTTPException(404, '批次不存在或云端数据已重置。')
        quote = market(code)
        if batch:
            if batch['keyword'] not in {code, quote['name']} and batch['query'].upper() not in {code,code+'.'+quote['exchange']}:
                raise ValueError('新闻批次与目标个股不匹配，请重新选择。')
            raw = [item['raw'] for item in batch['observations']]
            stamp = batch['fetched_at']
        else:
            if not lock.acquire(blocking=False):
                raise HTTPException(429, '已有新闻采集任务，请稍后再试。')
            try:
                _, raw = fetch_news(quote['name'], body.pages)
                stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
            finally:
                lock.release()
        return analyze(quote, raw, stamp, body.mode, batch['id'] if batch else None)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except NoBars as exc:
        raise HTTPException(404, '未找到该股的行情记录。') from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


app.mount('/', StaticFiles(directory=Path(__file__).resolve().parent.parent / 'frontend', html=True), name='frontend')
