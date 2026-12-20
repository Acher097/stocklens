"""Target-level event polarity for Chinese financial titles and excerpts."""
import hashlib
import re
from datetime import datetime, timedelta, timezone

from .collector import canonical_url, clean_text
from .market import NAMES

CST = timezone(timedelta(hours=8))
# Each direction expresses the wording of an event, not its effect on price.
RULES = (
    ('现金分配', 1, r'现金红利|派现|派发.{0,5}红利|中期分红|年度分红|现金分红|分红(?=[落达将超])|分红$|分红方案|权益分派|每?10派\d'),
    ('持仓变化', 1, r'增持|加仓|举牌'),
    ('持仓变化', -1, r'减持|减仓|清仓'),
    ('资金流向', 1, r'净流入|净买入'),
    ('资金流向', -1, r'净流出|净卖出'),
    ('回购', 1, r'回购(?:公司|本公司)?(?:股份|股票)|股份回购|回购金额|回购计划|回购超'),
    ('业绩', 1, r'扭亏(?:为盈)?|预增|业绩超预期|减亏|亏损收窄|(?:利润|净利|营收|营业收入|收入|业绩|盈利).{0,6}?(?:增长|上升|大增|同比增|翻倍)'),
    ('业绩', -1, r'首亏|预亏|预减|业绩不及预期|由盈转亏|陷入亏损|(?:业绩|净利|公司)亏损(?!收窄)|(?:利润|净利|营收|营业收入|收入|业绩|盈利).{0,6}?(?:下滑|下降|减少|大降|同比降)'),
    ('订单合作', 1, r'中标|签订.{0,6}合同|签署.{0,6}协议|获得.{0,8}订单|拿下.{0,12}大单|达成.{0,4}合作'),
    ('订单合作', -1, r'丢失订单|取消订单|终止.{0,5}(?:合同|合作|协议)'),
    ('销量', 1, r'(?:销量|交付量|销售额).{0,6}?(?:增长|大增|上升|同比增|创新高)'),
    ('销量', -1, r'(?:销量|交付量|销售额).{0,6}?(?:下降|下滑|同比降|锐减)'),
    ('生产经营', 1, r'恢复生产|正式投产|获批上市|通过审批|获准上市'),
    ('生产经营', -1, r'暂停生产|停产|召回|产品滞销|产能过剩'),
    ('合规风险', -1, r'立案调查|收到.{0,5}监管函|行政处罚|被调查|强制退市|被罚|信披违规'),
    ('诉讼风险', -1, r'被起诉|被诉|起诉|涉诉|仲裁|诉讼'),
    ('债务风险', -1, r'债务违约|债券违约|债务逾期|资金链断裂|破产清算'),
)
COMPILED = [(cat, sign, re.compile(pattern)) for cat, sign, pattern in RULES]
NEGATIVE = re.compile(r'未能|没有|并未|并非|不再|从未|不存在|无意|尚未|未|否认|澄清|取消|终止|不会|不拟|不计划|谣言|不实')
SPLITTER = re.compile(r'[。，；;！？!?\n|丨]|(?<!\d),|,(?!\d)')
LISTING = re.compile(r'前十[大名]|成[份分]股|持股市值|权重股|重仓股|排名前|位居|排名居|名单|居前|榜单')
COMPANY_CODE = re.compile(r'(?<!\d)(?:60[0135]|68[89]|00[0123]|30[012]|920)\d{3}(?!\d)')


def published(text):
    dt = datetime.fromisoformat(text)
    return (dt if dt.tzinfo else dt.replace(tzinfo=CST)).astimezone(CST)


def documents(raw):
    """Apply the stage 2 URL and excerpt identity tests within one retrieval."""
    unique, seen_url, seen_body = [], set(), set()
    counts = dict(received=len(raw), invalid=0, duplicate=0)
    for item in raw:
        title, body = clean_text(item.get('title')), clean_text(item.get('content'))
        url = canonical_url(item.get('url', ''))
        try:
            stamp = item.get('date') or ''
            if len(stamp) < 16 or not (title and body and url):
                raise ValueError
            when = published(stamp)
        except (ValueError, TypeError):
            counts['invalid'] += 1
            continue
        fingerprint = hashlib.sha256(''.join(body.casefold().split()).encode()).hexdigest()
        if url in seen_url or fingerprint in seen_body:
            counts['duplicate'] += 1
            continue
        seen_url.add(url)
        seen_body.add(fingerprint)
        unique.append(dict(title=title, content=body, media=clean_text(item.get('mediaName')) or '来源未标注',
                           url=url, published_at=when.isoformat(timespec='seconds')))
    counts['unique'] = len(unique)
    return sorted(unique, key=lambda r:r['published_at']), counts


def extract(document, code, name):
    """Restrict hits to the target clause. A headline about an ETF is not a company event."""
    target = re.compile('|'.join([rf'(?<!\d){code}(?!\d)'] + ([re.escape(name)] if name != code else [])))
    others = [nm for key,nm in NAMES.items() if key != code and nm != name]
    hits, suppressed = {}, []
    mentioned = False
    for key, weight in [('title', 1.0), ('content', 0.7)]:
        for part in SPLITTER.split(document[key]):
            clause = part.strip()
            anchors = list(target.finditer(clause))
            if not anchors:
                continue
            mentioned = True
            # Ignore comparative lists and other explicitly named issuers.
            if any(x in clause for x in others) or any(x != code for x in COMPANY_CODE.findall(clause)):
                continue
            if re.search(r'参股|被投企业|供应商|客户包括|股东为', clause):
                continue
            for event, direction, pattern in COMPILED:
                if event in ('持仓变化', '资金流向') and ('ETF' in clause.upper() or LISTING.search(clause)):
                    continue
                for match in pattern.finditer(clause):
                    anchor = min(anchors, key=lambda a:abs(a.start()-match.start()))
                    if max(match.start()-anchor.end(), anchor.start()-match.end(), 0)>24:
                        continue
                    before = clause[max(0,match.start()-7):match.start()]
                    after = clause[match.end():match.end()+7]
                    if NEGATIVE.search(before) or re.search('未能|没有|并未|不再|未增|未降', match.group()) or re.search(r'不实|系谣言|被否认|未获通过|未实施|未能实现|已取消|计划终止|已终止|被取消',after):
                        suppressed.append(match.group())
                        continue
                    if event == '现金分配' and re.search('分红率|分红融资比|分红能力|累计|总额榜|分红榜',clause):
                        continue
                    start = max(0,min(anchor.start(),match.start())-8)
                    fragment = clause[start:start+50]
                    hits.setdefault((event, direction), dict(event=event, sign=direction,
                        weight=weight, field=key, term=match.group(), fragment=fragment))
    return dict(mentioned=mentioned, hits=list(hits.values()), suppressed=suppressed)
