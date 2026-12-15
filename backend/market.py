"""Daily, unadjusted A-share bars. All internal volumes are expressed in shares."""
from collections import OrderedDict
from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
import re
import statistics
import threading
import time

import httpx

from .collector import STOCKS

SINA = 'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData'
TENCENT = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
SNAPSHOTS = Path(__file__).resolve().parents[1] / 'data' / 'daily'
NAMES = {**STOCKS, '600000': '浦发银行', '000333': '美的集团', '600030': '中信证券',
         '000651': '格力电器', '601398': '工商银行', '300059': '东方财富', '920001': '纬达光电'}
SIZE = 550
TTL = 300
_cache = OrderedDict()
_guard = threading.Lock()
_locks = [threading.Lock() for _ in range(32)]


class NoBars(Exception):
    pass


def symbol_for(text):
    value = text.strip().upper()
    match = re.fullmatch(r'(?:([A-Z]{2}))?([0-9]{6})(?:\.([A-Z]{2}))?', value)
    if not match:
        raise ValueError('请输入六位 A 股代码，如 600519 或 000001.SZ。')
    prefix, code, suffix = match.groups()
    if code.startswith(('600', '601', '603', '605', '688', '689')):
        market = 'SH'
    elif code.startswith(('000', '001', '002', '003', '300', '301', '302')):
        market = 'SZ'
    elif code.startswith(('920', '43', '83', '87', '88')):
        market = 'BJ'
    else:
        raise ValueError('暂不支持该代码，请输入沪、深或北交所的 A 股代码。')
    if (prefix and suffix) or (prefix or suffix or market) != market:
        raise ValueError('代码与交易所不匹配。')
    return market.lower() + code


def normalize(raw):
    """Input order is date, open, close, high, low, volume (shares)."""
    clean = {}
    for day, op, close, high, low, volume in raw:
        day = date.fromisoformat(day).isoformat()
        op, close, high, low, volume = map(float, (op, close, high, low, volume))
        if not all(map(math.isfinite, (op, close, high, low, volume))):
            raise ValueError('非有限数值')
        if not (0 < low <= min(op, close) <= max(op, close) <= high and volume >= 0):
            raise ValueError('异常日线')
        clean[day] = dict(date=day, open=op, high=high, low=low, close=close, volume=round(volume))
    if not clean:
        raise NoBars
    return [clean[d] for d in sorted(clean)]


def sina(client, symbol):
    r = client.get(SINA, params=dict(symbol=symbol, scale=240, ma='no', datalen=SIZE))
    r.raise_for_status()
    rows = r.json()
    if rows is None or rows == []:
        raise NoBars
    return normalize((v['day'], v['open'], v['close'], v['high'], v['low'], v['volume']) for v in rows)


def tencent(client, symbol, count):
    r = client.get(TENCENT, params={'param': f'{symbol},day,,,{count},'})
    r.raise_for_status()
    payload = r.json()
    data = payload.get('data')
    if isinstance(data, list) and not data:
        raise NoBars
    stock = data[symbol]
    info = stock.get('qt', {}).get(symbol, [])
    if info and info[2] != symbol[2:]:
        raise ValueError('代码不匹配')
    name = info[1] if info else None
    if count == 1:
        return name, []
    # Tencent reports STAR board volumes in shares, regular A shares in lots.
    multiplier = 1 if symbol.startswith(('sh688', 'sh689')) else 100
    rows = normalize((*v[:5], float(v[5]) * multiplier) for v in stock['day'])
    return name, rows


SOURCE_ERRORS = (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError, NoBars)


def fetch_daily(symbol):
    code = symbol[2:]
    name = NAMES.get(code)
    with httpx.Client(timeout=httpx.Timeout(5, connect=3), headers={'User-Agent': 'Mozilla/5.0'}) as client:
        try:
            rows = sina(client, symbol)
            source = '新浪财经'
        except SOURCE_ERRORS as first:
            try:
                label, rows = tencent(client, symbol, SIZE)
                name = label or name
                source = '腾讯证券'
            except SOURCE_ERRORS as second:
                if isinstance(first, NoBars) and isinstance(second, NoBars):
                    raise NoBars from second
                raise RuntimeError('行情源暂时不可用，请稍后刷新或切换股票。') from second
        if not name:
            try:
                name, _ = tencent(client, symbol, 1)
            except SOURCE_ERRORS:
                pass  # Unknown name must not invalidate otherwise verified bars.
    return dict(code=code, exchange=symbol[:2].upper(), name=name or code, source=source,
                fetched_at=datetime.now(timezone.utc).isoformat(timespec='seconds'), rows=rows)


def features(rows):
    """Calculate on full history before zooming; a day never uses subsequent prices."""
    result, prices, volumes = [], [], []
    fast = slow = rows[0]['close']
    dea = 0.0
    for row in rows:
        price = row['close']
        prev = prices[-1] if prices else None
        prices.append(price)
        ma = {f'ma{n}': statistics.fmean(prices[-n:]) if len(prices) >= n else None for n in (5, 10, 20)}
        mid = ma['ma20']
        sd = statistics.pstdev(prices[-20:], mu=mid) if mid is not None else None
        fast += (price - fast) * 2 / 13
        slow += (price - slow) * 2 / 27
        dif = fast - slow
        dea += (dif - dea) * 2 / 10
        baseline = statistics.fmean(volumes[-5:]) if len(volumes) >= 5 else None
        ratio = row['volume'] / baseline if baseline else None
        volumes.append(row['volume'])
        stats = dict(**ma, boll_mid=mid, boll_upper=mid + 2*sd if mid else None,
                     boll_lower=mid - 2*sd if mid else None, dif=dif, dea=dea, macd=2*(dif-dea),
                     prev_close=prev, change=price-prev if prev else None,
                     pct=(price/prev - 1)*100 if prev else None, volume_ratio=ratio)
        result.append({**row, **{key: round(val, 6) if val is not None else None for key, val in stats.items()},
                       'spike': ratio is not None and ratio >= 2})
    return result


def snapshot(symbol):
    path = SNAPSHOTS / f'{symbol}.json'
    if path.is_file():
        doc = json.loads(path.read_text(encoding='utf-8'))
        if doc['exchange'].lower() + doc['code'] == symbol:
            return doc
    return None


def market(text, refresh=False):
    symbol = symbol_for(text)
    # Serialize concurrent requests for a given symbol and bound memory on a free instance.
    with _locks[int(symbol[2:]) % len(_locks)]:
        with _guard:
            stamp, old = _cache.get(symbol, (0, None))
        if old and time.monotonic() - stamp < (10 if refresh else TTL):
            return {**old, 'state': 'cached' if old['state'] == 'fresh' else old['state']}
        try:
            doc = fetch_daily(symbol)
            state = 'fresh'
        except (RuntimeError, NoBars):
            if old:
                return {**old, 'state': 'stale' if old['state'] != 'snapshot' else 'snapshot'}
            doc = snapshot(symbol)
            if not doc:
                raise
            state = 'snapshot'
        doc.update(rows=features(doc['rows']), state=state, unit='股', adjustment='不复权', period='日线')
        with _guard:
            _cache[symbol] = (time.monotonic(), doc)
            _cache.move_to_end(symbol)
            if len(_cache) > 48:
                _cache.popitem(last=False)
        return doc
