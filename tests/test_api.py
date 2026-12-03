import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_startup_and_frontend():
    assert client.get('/api/health').json()['status'] == 'ok'
    assert 'StockLens' in client.get('/').text
    assert client.get('/app.js').status_code == 200


@pytest.mark.parametrize('code', ['600519', '300750', '000001', '600036', '002594'])
def test_stock_chain(code):
    data = client.get(f'/api/stocks/{code}').json()
    assert data['stock']['code'] == code
    assert data['meta']['mode'] == 'mock'
    assert len(data['history']) == 30
    assert data['quote']['price'] == data['history'][-1]['close']
    assert data['quote']['period_high'] == max(p['close'] for p in data['history'])
    assert all(n['is_mock'] and code in n['id'] for n in data['news'])


@pytest.mark.parametrize('period', [7, 30, 90])
def test_period_and_determinism(period):
    first = client.get(f'/api/stocks/600519.SH?period={period}').json()
    second = client.get(f'/api/stocks/600519?period={period}').json()
    assert first == second
    assert len(first['history']) == period


@pytest.mark.parametrize('path,status', [('/api/stocks/abc', 422), ('/api/stocks/999999', 404), ('/api/stocks/600519.SZ', 404), ('/api/stocks/600519?period=15', 422)])
def test_error_paths(path, status):
    assert client.get(path).status_code == status


def test_list_and_cors():
    assert len(client.get('/api/stocks').json()['items']) == 5
    response = client.get('/api/health', headers={'Origin': 'http://localhost:5173'})
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5173'


def test_different_stocks_have_different_data():
    a, b = [client.get(f'/api/stocks/{code}').json() for code in ['600519', '000001']]
    assert a['history'] != b['history']
    assert a['news'] != b['news']
