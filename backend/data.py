"""Deterministic teaching fixtures. No market data or real news is represented."""
from datetime import date, timedelta
import math
import random

STOCKS = [
    dict(code="600519", name="贵州茅台", market="SH", sector="食品饮料", base=1458.30, seed=519, theme="消费需求与渠道"),
    dict(code="300750", name="宁德时代", market="SZ", sector="电力设备", base=258.65, seed=750, theme="储能与动力电池"),
    dict(code="000001", name="平安银行", market="SZ", sector="银行", base=11.42, seed=1, theme="资产质量与信贷"),
    dict(code="600036", name="招商银行", market="SH", sector="银行", base=38.76, seed=36, theme="零售金融与利率"),
    dict(code="002594", name="比亚迪", market="SZ", sector="汽车", base=296.80, seed=594, theme="新能源汽车与出口"),
]
AS_OF = "2026-12-02"


def history(stock):
    rng = random.Random(stock["seed"])
    days, day = [], date.fromisoformat(AS_OF)
    while len(days) < 90:
        if day.weekday() < 5:
            days.append(day.isoformat())
        day -= timedelta(days=1)
    price = stock["base"] * .92
    points = []
    for i, day in enumerate(reversed(days)):
        price *= 1 + rng.uniform(-.017, .018) + .002 * math.sin(i / 8)
        points.append(dict(date=day, close=round(price, 2), volume=rng.randint(80000, 650000) * 100))
    scale = stock["base"] / points[-1]["close"]
    for p in points:
        p["close"] = round(p["close"] * scale, 2)
    return points


def news(stock):
    name, theme = stock["name"], stock["theme"]
    items = [
        ("经营观察", f"{name}：围绕{theme}梳理经营线索", f"这是一条教学示例：研究者围绕{name}的{theme}整理观察问题。后续应结合正式公告核实，不代表公司已发布相关消息。"),
        ("行业动态", f"行业样本：{theme}有哪些值得跟踪的变化？", f"模拟行业资讯讨论需求、成本与竞争格局。材料仅用于演示{name}相关新闻的展示与筛选，不构成真实报道。"),
        ("风险跟踪", f"风险清单：关注{name}的预期与不确定性", "教学样本列出需求波动、成本变化和政策环境等观察维度。这里没有经过核实的事件，也不提供投资建议。"),
        ("研究笔记", f"文本研究练习：如何阅读{name}的公告", "建议先识别主体、时间、指标和原文依据，再区分事实陈述与观点表达。此文为人工编写的示例文本。"),
    ]
    return [dict(id=f"{stock['code']}-{i}", title=t, category=c, body=b, source="人工编写 · 教学样本", published_at=f"{AS_OF} {15-i:02d}:20", is_mock=True) for i, (c, t, b) in enumerate(items)]


def snapshot(stock, period):
    all_points = history(stock)
    points = all_points[-period:]
    latest, previous = all_points[-1], all_points[-2]
    change = round(latest["close"] - previous["close"], 2)
    return dict(
        stock={k: stock[k] for k in ("code", "name", "market", "sector")},
        quote=dict(price=latest["close"], previous_close=previous["close"], change=change,
                   change_pct=round(change / previous["close"] * 100, 2), volume=latest["volume"],
                   period_high=max(p["close"] for p in points), period_low=min(p["close"] for p in points)),
        history=points, news=news(stock),
        meta=dict(mode="mock", as_of=AS_OF, currency="CNY", period=period,
                  source="固定随机种子生成的教学演示数据", note="日期仅排除周末，未模拟法定休市日；价格与新闻均不是真实市场信息。"),
    )
