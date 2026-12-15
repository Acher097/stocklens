"""Run from repository root with python -m scripts.daily_samples."""
import json
from backend.market import SNAPSHOTS, fetch_daily, symbol_for

if __name__ == '__main__':
    SNAPSHOTS.mkdir(exist_ok=True)
    for code in ['600519', '300750', '000001', '002594', '688981', '600000', '601318', '600036']:
        symbol = symbol_for(code)
        doc = fetch_daily(symbol)
        print(symbol, doc['source'], len(doc['rows']), doc['rows'][-1])
        (SNAPSHOTS / f'{symbol}.json').write_text(json.dumps(doc, ensure_ascii=False,
                                                           separators=(',', ':')) + '\n', encoding='utf-8')
