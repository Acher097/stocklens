"""Offline checks on both providers, calculation and public HTTP contracts."""
from datetime import date, timedelta
from math import sqrt
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from backend import market as m
from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    m._cache.clear()
    monkeypatch.setattr(m, 'fetch_daily', lambda s: m.snapshot(s))
    yield
    m._cache.clear()


@pytest.mark.parametrize(('given','expected'), [
    ('600519.SH', 'sh600519'), ('000001','sz000001'), ('sz300750','sz300750'),
    ('688981','sh688981'), ('920001.BJ','bj920001')])
def test_symbol(given, expected):
    assert m.symbol_for(given) == expected


@pytest.mark.parametrize('given',['600519.SZ', 'sh600519.SH','999999','12345','QQQ','000001.SH'])
def test_invalid(given):
    assert client.get('/api/market/'+given).status_code == 422


def test_rows():
    a, b = ['2025-01-02',8,9,10,7,600], ['2025-01-03',9,8,10,7,800]
    assert [row['volume'] for row in m.normalize([b,a,a])] == [600,800]
    for bad in [[*a[:3],5,7,600], [*a[:5],-5], [*a[:5],'nan']]:
        with pytest.raises(ValueError):
            m.normalize([bad])


def test_indicators():
    rows = m.normalize(((date(2025,1,1)+timedelta(days=i)).isoformat(),i,i,i,i,200 if i==20 else 100)
                       for i in range(1,21))
    data = m.features(rows)
    assert data[3]['ma5'] is None and data[4]['ma5'] == 3
    assert data[8]['ma10'] is None and data[9]['ma10'] == 5.5
    assert data[18]['boll_upper'] is None
    assert data[-1]['boll_mid'] == 10.5
    assert data[-1]['boll_lower'] == pytest.approx(10.5 - 2*sqrt(33.25), abs=1e-6)
    assert data[-1]['boll_upper'] == pytest.approx(10.5 + 2*sqrt(33.25), abs=1e-6)
    assert data[0]['macd'] == 0 and data[0]['pct'] is None
    assert data[1]['macd'] == pytest.approx(2*(2/13 - 2/27)*0.8, abs=1e-6)
    assert data[-1]['volume_ratio'] == 2 and data[-1]['spike']
    assert data[4]['volume_ratio'] is None
    assert data[:-1] == m.features(rows[:-1])


def test_sources():
    def reply(request):
        if request.url.host == 'money.finance.sina.com.cn':
            return httpx.Response(200,json=[dict(day='2025-09-03',open='9',close='10',high='11',low='8',volume='35406')])
        key=request.url.params['param'].split(',')[0]
        return httpx.Response(200,json={'data':{key:{'day':[['2025-09-03',9,10,11,8,354]],
                                                     'qt':{key:['1','示例',key[2:]]}}}})
    with httpx.Client(transport=httpx.MockTransport(reply)) as c:
        assert m.sina(c,'sh600519')[-1]['volume']==35406
        assert m.tencent(c,'sz000001',550)[1][-1]['volume']==35400
        assert m.tencent(c,'sh688981',550)[1][-1]['volume']==354


def test_snapshots():
    files = list(m.SNAPSHOTS.glob('*.json'))
    assert len(files) >= 6
    for path in files:
        doc = json.loads(path.read_text(encoding='utf-8'))
        assert m.symbol_for(doc['code']) == path.stem
        rows = doc['rows']
        assert len(rows)>250
        assert rows==m.normalize((d['date'],d['open'],d['close'],d['high'],d['low'],d['volume']) for d in rows)


def test_api():
    assert client.get('/api/health').json()['version'] == '3.0.0'
    assert '行情看板' in client.get('/').text
    doc = client.get('/api/market/600519').json()
    assert doc['state']=='fresh' and doc['unit']=='股'
    summary = client.get('/api/market/600519?summary=true').json()
    assert summary['state']=='cached' and summary['rows']==doc['rows'][-20:]


def test_outage(monkeypatch):
    def offline(symbol):
        raise RuntimeError('offline')
    monkeypatch.setattr(m, 'fetch_daily', offline)
    doc = client.get('/api/market/000001').json()
    assert doc['state']=='snapshot' and doc['code']=='000001'
    assert client.get('/api/market/601888').status_code==502
    def empty(symbol):
        raise m.NoBars
    monkeypatch.setattr(m,'fetch_daily',empty)
    assert client.get('/api/market/600999').status_code==404
