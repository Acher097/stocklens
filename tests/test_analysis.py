import json
from statistics import fmean

from fastapi.testclient import TestClient
import pytest

from backend import main, storage
from backend.analysis import sample, analyze, session, combine, direction, STUDY
from backend.events import published, documents, extract
from backend.market import features
from backend.storage import save_batch
from scripts.study import export

api = TestClient(main.app)


def event(title, body='公开报道'):
    return extract(dict(title=title,content=body),'600519','贵州茅台')


def row(i, title='贵州茅台拟回购股份', date='2026-12-17 18:00:01'):
    return dict(date=date,title=title,content=f'第{i}份样例',url=f'https://example.com/{i}')


def quotes():
    q=json.loads((STUDY/'600519.json').read_text(encoding='utf-8'))['market']
    q['rows']=features(q['rows'])
    q['state']='fresh'
    return q


@pytest.mark.parametrize('stamp,expected',[
    ('2026-12-11 14:59:59','2026-12-11'), ('2026-12-11 15:00:00','2026-12-14'),
    ('2026-12-12 09:00:00','2026-12-14'), ('2026-12-13 23:59:59','2026-12-14'),
    ('2026-12-14T07:00:00Z','2026-12-16'), ('2026-12-15 10:00:00','2026-12-16'),
    ('2026-12-16 15:00:01',None)])
def test_alignment(stamp, expected):
    days=['2026-12-11','2026-12-14','2026-12-16']
    assert session(days,published(stamp))==expected


@pytest.mark.parametrize('title',[
    '贵州茅台未减持股票','贵州茅台否认回购股份','贵州茅台净利润未增长',
    '贵州茅台股价涨停','另一家公司被调查，贵州茅台召开大会',
    '宁德时代预增，贵州茅台召开会议','贵州茅台减持计划终止',
    '贵州茅台参股企业利润下降','权重股贵州茅台和宁德时代获增持'])
def test_no_false_signal(title):
    assert not event(title)['hits']


def test_attribution_and_polarity():
    x=event('其他企业强制退市；贵州茅台中期分红','贵州茅台获增持')
    assert [(h['sign'],h['weight']) for h in x['hits']]==[(1,1),(1,.7)]
    assert event('贵州茅台净利润同比下降')['hits'][0]['sign']==-1
    assert event('600519净流出2亿元')['hits'][0]['sign']==-1


def test_clean_and_dedupe():
    a=row(1)
    docs,c=documents([a,dict(a,url='https://example.com/2'),dict(a,content='不同内容'),row(3,date='bad'),dict(row(4),url='file:///x')])
    assert len(docs)==1 and c['invalid']==2 and c['duplicate']==2


def test_combine_and_conflict():
    bar=quotes()['rows'][-1]
    hits=[dict(event='分红',weight=w,sign=1,term='分红',field='title',fragment='分红') for w in [.7,1,1]]
    docs=[dict(hits=[h],id=i,published_at=bar['date']) for i,h in enumerate(hits)]
    d=combine(bar,docs)
    assert len(d['events'])==1 and d['text']==50 and d['events'][0]['example']==1
    assert d['fusion']==pytest.approx(.4*50+.6*d['tape'])
    docs[-1]['hits'][0]['sign']=-1
    assert combine(bar,docs)['text']==0
    assert combine(bar,[])['fusion'] is None
    assert (direction(-10),direction(9.99),direction(10))==('偏弱','中性','偏强')


def test_pending_future_outside_and_no_lookahead():
    q=quotes()
    q['fetched_at']='2026-12-18 14:59:59'
    docs=[row(1),row(2,date='2026-12-11 14:59:59'),row(3,date='2026-12-20 17:10:00')]
    a=analyze(q,docs,'2026-12-18 14:59:59')
    assert a['end']=='2026-12-17'
    assert a['counts']['pending']==1 and a['counts']['future']==1
    assert sample('600519')['days'][0]['date']=='2026-12-14'
    b=analyze(quotes(), docs,'2026-12-19 10:00:00')
    assert b['counts']['outside']==1 and b['summary']['n']==1
    zero=analyze(q,[],'2026-12-18 14:59:59')
    assert zero['summary']['fusion'] is None and zero['summary']['label']=='证据不足'


def test_snapshot_integrity_and_sensitivity(tmp_path):
    s=sample('600519')
    c=s['counts']
    assert c['received']==c['invalid']+c['duplicate']+c['unique']==200
    assert c['unique']==c['aligned']+c['outside']+c['pending']+c['future']
    assert c['aligned']==c['scored']+c['unscored']
    assert c['pending']==28 and c['groups']==7
    assert s['summary']['n']==5
    assert s['summary']['fusion']==pytest.approx(fmean(d['fusion'] for d in s['days']))
    assert s['summary']['sensitivity'][1]==pytest.approx(s['summary']['fusion'])
    assert all(-100<=d[k]<=100 for d in s['days'] for k in ['text','tape','fusion'])
    path=export(s,tmp_path)
    assert 'window.STOCKLENS_REPORT=' in path.read_text(encoding='utf-8')
    assert json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))==s


def test_http_validation(monkeypatch):
    assert api.get('/analysis.html').status_code==200
    assert api.get('/api/analysis/sample').json()==sample('600519')
    for args in [dict(code='123456'),dict(code='600519',mode='batch'),
                 dict(code='300750',mode='sample'),dict(code='600519',pages=11)]:
        assert api.post('/api/analysis',json=args).status_code==422
    monkeypatch.setattr(main,'market',lambda code:quotes())
    monkeypatch.setattr(main,'fetch_news',lambda *args:([],[row(1)]))
    assert api.post('/api/analysis',json=dict(code='600519')).json()['summary']['n']==1


def test_archive_keeps_its_own_time_window(tmp_path,monkeypatch):
    monkeypatch.setenv('STOCKLENS_DB',str(tmp_path/'history.sqlite3'))
    monkeypatch.setattr(main,'market',lambda code:quotes())
    monkeypatch.setattr(storage,'now',lambda:'2026-12-14T08:00:00+00:00')
    batch=save_batch('600519','贵州茅台',[],[row(1,date='2026-12-14 11:00:00')])
    args=dict(mode='batch',batch_id=batch['id'],code='600519')
    assert api.post('/api/analysis',json=args).json()['end']=='2026-12-14'
    assert api.post('/api/analysis',json={**args,'batch_id':808}).status_code==404
    other=save_batch('300750','宁德时代',[],[row(1)])
    assert api.post('/api/analysis',json={**args,'batch_id':other['id']}).status_code==422
