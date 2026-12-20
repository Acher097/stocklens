import json
import pytest
from fastapi.testclient import TestClient
from backend import main
from backend.collector import clean_text, normalize_query, canonical_url, parse_response
from backend.storage import save_batch, get_batch, export_all


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv('STOCKLENS_DB',str(tmp_path/'test.sqlite3'))
    monkeypatch.delenv('RENDER',raising=False)
    monkeypatch.delenv('STOCKLENS_STORAGE_MODE',raising=False)


def row(url='https://finance.eastmoney.com/a/1.html', content='<em>茅台</em> &amp; 市场\n动态', title='<em>茅台</em>新闻'):
    return {'code':'1','title':title,'content':content,'url':url,'date':'2026-12-04 10:00:00','mediaName':'测试媒体'}


def test_cleaning():
    assert clean_text('<p>Ａ<em>股</em>&nbsp; 新闻</p><script>evil()</script>\u200b')=='A股 新闻'
    assert clean_text('a\n\t  b')=='a b'


def test_query_mapping():
    assert normalize_query('600519.SH')==('600519.SH','贵州茅台')
    assert normalize_query(' 储能 ')==('储能','储能')
    assert normalize_query('601888')[1]=='601888'


@pytest.mark.parametrize('query',['','123','a\x00b','a'*61])
def test_invalid_query(query):
    with pytest.raises(ValueError):normalize_query(query)


def test_jsonp():
    payload={'code':0,'result':{'cmsArticleWebOld':[row()]}}
    assert len(parse_response('callback('+json.dumps(payload)+');')[1])==1
    with pytest.raises(ValueError):parse_response('callback({"code":0,"result":{}})')


def test_canonical_url():
    assert canonical_url('http://finance.eastmoney.com/a/1.html?x=2#top')=='https://finance.eastmoney.com/a/1.html'
    assert canonical_url('javascript:alert(1)')==''


def test_dedup_retains_every_raw_observation():
    items=[row(),row('http://finance.eastmoney.com/a/1.html?tracking=1'),row('https://finance.eastmoney.com/a/2.html'),row(content=''),row('https://finance.eastmoney.com/a/3.html','不同文本')]
    batch=save_batch('600519','贵州茅台',[{'text':'raw response'}],items)
    assert (batch['received'],batch['inserted'],batch['duplicates'],batch['invalid'])==(5,2,2,1)
    assert len(batch['documents'])==2
    assert '<em>' in batch['documents'][0]['raw_title']
    assert all('<em>' not in d['content'] for d in batch['documents'])
    export=export_all(batch['id'])
    assert len(export['observations'])==5
    assert export['responses'][0]['text']=='raw response'
    repeat=save_batch('茅台','茅台',[],[items[0],items[-1]])
    assert repeat['inserted']==0 and repeat['duplicates']==2
    assert len(get_batch(repeat['id'])['documents'])==2


def test_api_collection_and_export(monkeypatch):
    monkeypatch.setattr(main,'fetch_news',lambda *args:([{'text':'fixture'}],[row()]))
    c=TestClient(main.app)
    assert c.get('/api/health').json()['mode']=='market-news-analysis'
    assert c.get('/api/documents').json()['documents']==[]
    assert c.post('/api/collect',json={'query':'123'}).status_code==422
    assert c.post('/api/collect',json={'query':'600519','pages':4}).status_code==422
    r=c.post('/api/collect',json={'query':'600519'})
    assert r.status_code==200 and r.json()['inserted']==1
    assert c.get('/api/export/1').json()['observations'][0]['raw']['title']==row()['title']
    assert c.get('/api/documents?batch_id=999').status_code==404
    assert len(c.get('/api/batches').json()['items'])==1
    assert c.get('/').status_code==200


def test_upstream_failure_does_not_create_batch(monkeypatch):
    def fail(*args):raise RuntimeError('upstream failed')
    monkeypatch.setattr(main,'fetch_news',fail)
    c=TestClient(main.app)
    assert c.post('/api/collect',json={'query':'贵州茅台'}).status_code==502
    assert c.get('/api/batches').json()['items']==[]


def test_cloud_storage_disclosure(monkeypatch):
    c=TestClient(main.app)
    assert c.get('/api/health').json()['storage_persistent'] is True
    monkeypatch.setenv('STOCKLENS_STORAGE_MODE','ephemeral')
    info=c.get('/api/health').json()
    assert info['storage_persistent'] is False
    assert info['version']=='4.0.0'
    assert 'storage-notice' in c.get('/news.html').text
    monkeypatch.delenv('STOCKLENS_STORAGE_MODE')
    monkeypatch.setenv('RENDER','true')
    assert c.get('/api/health').json()['storage_persistent'] is False
