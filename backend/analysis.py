"""As-of-close alignment and descriptive synthesis. No future sessions or return labels."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
from statistics import fmean

from .events import CST, documents, extract, published
from .market import features, symbol_for

STUDY = Path(__file__).resolve().parents[1] / 'data' / 'study'
MODEL = 'SL-EVENT-1'
TEXT_WEIGHT = 0.4


def sample(code):
    symbol = symbol_for(code)
    file = STUDY / (symbol[2:]+'.json')
    if not file.exists():
        raise ValueError('该股票没有冻结样本，请使用在线分析。')
    data = json.loads(file.read_text(encoding='utf-8'))
    quote = data['market']
    if quote['code'] != symbol[2:] or quote['exchange'] != symbol[:2].upper():
        raise ValueError('样本代码不匹配。')
    quote.update(rows=features(quote['rows']), state='study')
    return analyze(quote, data['news'], data['collected'], 'sample')


def session(days, instant):
    """Locate the first close strictly after the publication in the actual bar series."""
    day = instant.astimezone(CST).date().isoformat()
    i = bisect_right(days, day)
    if i and days[i-1] == day and instant.astimezone(CST).hour < 15:
        i -= 1
    return days[i] if i < len(days) else None


def clamp(x):
    return max(-1., min(1., x))


def direction(x):
    if x is None:
        return '证据不足'
    return '偏强' if x >= 10 else '偏弱' if x <= -10 else '中性'


def combine(bar, records):
    groups = {}
    for doc in records:
        for hit in doc['hits']:
            key = (hit['event'], hit['sign'])
            group = groups.setdefault(key, dict(event=key[0], sign=key[1], count=0, weight=0, ids=[]))
            group['count'] += 1
            group['ids'].append(doc['id'])
            if hit['weight'] > group['weight']:
                group.update(weight=hit['weight'], example=doc['id'], term=hit['term'],
                             fragment=hit['fragment'], field=hit['field'])
    events = list(groups.values())
    total = sum(g['weight'] for g in events)
    tone = 100 * sum(g['weight']*g['sign'] for g in events)/(1+total) if events else None
    close = bar['close']
    move = (close / bar['open'] - 1) * 100
    gap = (close / bar['ma5'] - 1) * 100 if bar['ma5'] else None
    momentum = bar['macd']/close * 100
    tape = 100 * (.5*clamp(move/2) + .3*clamp(gap/3) + .2*clamp(momentum)) if gap is not None else None
    fusion = TEXT_WEIGHT*tone+(1-TEXT_WEIGHT)*tape if tone is not None and tape is not None else None
    return dict(bar=bar, date=bar['date'], move=move, gap=gap, momentum=momentum,
                events=events, count=len(records), matched=sum(bool(d['hits']) for d in records),
                rolled=sum(d['published_at'][:10] < bar['date'] for d in records),
                text=tone, tape=tape, fusion=fusion, label=direction(fusion))


def fmt(n):
    return f'{n:+.1f}' if n is not None else '—'


def summary(days):
    paired = [d for d in days if d['fusion'] is not None]
    mean = lambda k: fmean(d[k] for d in paired) if paired else None
    t, m, f = [mean(k) for k in ('text', 'tape', 'fusion')]
    themes = Counter(g['event'] for d in paired for g in d['events'])
    out = dict(text=t, tape=m, fusion=f, label=direction(f), n=len(paired), themes=dict(themes),
               agreement=sum(d['text']*d['tape']>0 for d in paired),
               opposite=sum(d['text']*d['tape']<0 for d in paired))
    if not paired:
        return {**out, 'headline':'本窗口没有可配对的双侧证据',
                'reason':'没有交易日同时具备明确的公司事件和足够的日线数据，暂不合成指数。可扩大新闻采集范围或选择其他批次。',
                'contrast':'其余日期仅展示单侧观测，不将缺失值填为零。', 'sensitivity':[]}
    focus = max(paired, key=lambda d: abs(d['text']-d['tape']))
    best = paired[-1]
    topic = themes.most_common(1)[0][0]
    weight_test = [w*t+(1-w)*m for w in (.2, .4, .6)]
    relation = '方向相反' if t*m < 0 else '方向一致' if t*m > 0 else '存在抵消'
    headline = f'文本{direction(t)}，盘面{direction(m)}，综合{direction(f)}'
    reason = (f'{len(paired)} 个配对日中，{topic}出现于 {sum(any(g["event"]==topic for g in d["events"]) for d in paired)} 日。'
              f'文本与盘面均值{relation}，分别贡献 {fmt(.4*t)} 和 {fmt(.6*m)} 分。'
              f'最近配对日 {best["date"][5:]} 的综合分为 {fmt(best["fusion"])}。')
    if len(paired) < 3:
        reason += '可配对日期较少，仅作个案观察。'
    contrast = (f'{focus["date"][5:]} 两侧差距最大。文本 {fmt(focus["text"])}，盘面 {fmt(focus["tape"])}，'
                f'当日收盘较开盘 {focus["move"]:+.2f}%，相对 MA5 偏离 {focus["gap"]:+.2f}%。')
    return {**out, 'headline':headline, 'reason':reason, 'contrast':contrast, 'sensitivity':weight_test,
            'example_date':focus['date'], 'last_paired':best['date'], 'reading':reading(best, paired, topic)}


def reading(day, paired, topic):
    count = sum(sum(e['count'] for e in d['events'] if e['event']==topic) for d in paired)
    total = sum(sum(e['count'] for e in d['events']) for d in paired)
    prefix = f'“{topic}”占全部事件命中的 {count}/{total}，'
    prefix += '文本得分容易受到单一主题影响。' if count/total >= .5 else '报道主题相对分散。'
    relation = '高于' if day['gap']>0 else '低于' if day['gap']<0 else '等于'
    macd = '为正' if day['momentum']>0 else '为负' if day['momentum']<0 else '为零'
    coherent = day['move']*day['gap']>0 and day['move']*day['momentum']>0
    suffix = '三个盘面分量方向一致。' if coherent else '收盘相对开盘的变化与短期趋势并未完全同向。'
    return (prefix + f'{day["date"][5:]} 日内涨跌 {day["move"]:+.2f}%，收盘价{relation} MA5，'
            f'MACD 柱{macd}。'+suffix)


def analyze(quote, raw, collected, mode='online', batch_id=None):
    docs, counts = documents(raw)
    cutoff = published(quote['fetched_at'])
    bars = [b for b in quote['rows'] if b['volume']>0 and published(b['date']+'T15:00:00')<=cutoff]
    if not bars:
        raise ValueError('没有已收盘且有成交的日线，无法对齐。')
    all_days = [b['date'] for b in bars]
    if mode == 'batch' and docs:
        # Historical batches end at their last observable publication, never at today's price by default.
        valid_dates = [published(doc['published_at']) for doc in docs if published(doc['published_at']) <= published(collected)]
        anchor = session(all_days, valid_dates[-1]) if valid_dates else None
        if anchor:
            bars = bars[:bisect_right(all_days, anchor)]
    chosen = bars[-5:]
    if len(bars)<6:
        raise ValueError('已收盘日线不足 6 根，无法建立完整的五日窗口。')
    previous = bars[-6]['date']
    if mode == 'batch' and docs and docs[-1]['published_at'][:10] < all_days[0]:
        raise ValueError('历史批次早于现有日线范围，请使用更新批次。')
    buckets = {b['date']:[] for b in chosen}
    for idx, doc in enumerate(docs, 1):
        when = published(doc['published_at'])
        assigned = session(all_days, when)
        doc.update(id=idx, assigned=assigned)
        if when > published(collected):
            doc.update(status='future')
        elif not assigned:
            doc.update(status='pending')
        elif assigned not in buckets:
            doc.update(status='outside')
        else:
            doc.update(extract(doc, quote['code'], quote['name']))
            doc.update(status='scored' if doc['hits'] else 'unscored')
            buckets[assigned].append(doc)
    days = [combine(b,buckets[b['date']]) for b in chosen]
    for key in ['pending','future','outside','scored','unscored']:
        counts[key] = sum(d['status']==key for d in docs)
    counts.update(aligned=sum(d['count'] for d in days), groups=sum(len(d['events']) for d in days),
                  rolled=sum(d['rolled'] for d in days))
    return dict(model=MODEL, code=quote['code'], exchange=quote['exchange'], name=quote['name'],
                market_source=quote['source'], market_state=quote['state'], fetched_at=quote['fetched_at'],
                news_source='东方财富财经搜索', collected=collected, mode=mode, batch_id=batch_id,
                start=days[0]['date'], end=days[-1]['date'], previous=previous, counts=counts,
                text_weight=TEXT_WEIGHT, days=days, summary=summary(days), documents=docs)
