"""Real Eastmoney public news-search adapter. Titles and excerpts, not full articles."""
import json
import re
import time
import unicodedata
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit
import httpx

SOURCE_URL = 'https://search-api-web.eastmoney.com/search/jsonp'
STOCKS = {'600519': '贵州茅台', '300750': '宁德时代', '000001': '平安银行', '600036': '招商银行', '002594': '比亚迪', '601318': '中国平安', '600900': '长江电力', '000858': '五粮液', '601012': '隆基绿能', '688981': '中芯国际'}


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        elif tag in ('br', 'p', 'div', 'li') and not self.skip:
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        elif tag in ('p', 'div', 'li') and not self.skip:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def clean_text(value):
    parser = TextExtractor()
    parser.feed(unescape(str(value or '')))
    text = unicodedata.normalize('NFKC', ''.join(parser.parts))
    text = ''.join(c for c in text if unicodedata.category(c) not in ('Cc', 'Cf') or c.isspace())
    return re.sub(r'\s+', ' ', text).strip()


def normalize_query(query):
    query = unicodedata.normalize('NFKC', query).strip()
    if not query or len(query) > 60:
        raise ValueError('请输入 1–60 个字符的股票代码、公司名称或关键词。')
    if any(unicodedata.category(c).startswith('C') for c in query):
        raise ValueError('查询中不能包含控制字符。')
    if re.fullmatch(r'\d{6}(?:\.(?:SH|SZ|BJ))?', query.upper()):
        code = query[:6]
        return query.upper(), STOCKS.get(code, code)
    if query.isdigit():
        raise ValueError('股票代码需要六位数字。')
    return query, query


def canonical_url(url):
    try:
        p = urlsplit(str(url))
        if p.scheme not in ('http', 'https') or not p.hostname:
            return ''
        return urlunsplit(('https', p.netloc.lower(), p.path, '', ''))
    except ValueError:
        return ''


def parse_response(text):
    stripped = text.strip()
    if stripped.startswith('callback(') and stripped.rstrip(';').endswith(')'):
        stripped = stripped.rstrip(';')[9:-1]
    payload = json.loads(stripped)
    if payload.get('code') != 0:
        raise ValueError('数据源返回错误状态。')
    rows = payload.get('result', {}).get('cmsArticleWebOld')
    if not isinstance(rows, list):
        raise ValueError('数据源结构已变化，未返回新闻列表。')
    return payload, rows


def fetch_news(keyword, pages=2):
    responses, items = [], []
    with httpx.Client(timeout=httpx.Timeout(20, connect=8), follow_redirects=True,
                      headers={'User-Agent': 'Mozilla/5.0 StockLens-Teaching/2.0', 'Referer': 'https://so.eastmoney.com/'}) as client:
        for page in range(1, pages + 1):
            param = {'uid': '', 'keyword': keyword, 'type': ['cmsArticleWebOld'], 'client': 'web',
                     'clientType': 'web', 'clientVersion': 'curr', 'param': {'cmsArticleWebOld': {
                         'searchScope': 'default', 'sort': 'time', 'pageIndex': page, 'pageSize': 20}}}
            error = None
            for attempt in range(3):
                try:
                    response = client.get(SOURCE_URL, params={'cb': 'callback', 'param': json.dumps(param, ensure_ascii=False)})
                    response.raise_for_status()
                    text = response.content.decode('utf-8-sig')
                    _, rows = parse_response(text)
                    responses.append({'page': page, 'request_url': str(response.url), 'status': response.status_code, 'text': text})
                    items.extend(rows)
                    error = None
                    break
                except (httpx.HTTPError, ValueError, UnicodeError) as exc:
                    error = exc
                    if attempt < 2:
                        time.sleep(.5 * (attempt + 1))
            if error:
                raise RuntimeError('东方财富请求失败或响应格式变化，请稍后重试；本次不会写入不完整批次。') from error
            if not rows:
                break
            if page < pages:
                time.sleep(.5)
    return responses, items
