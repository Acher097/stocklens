"""Run from the project root: python -m scripts.collect_sample [query]."""
import json
import sys
from pathlib import Path
from backend.collector import normalize_query, fetch_news
from backend.storage import save_batch, export_all

query, keyword = normalize_query(sys.argv[1] if len(sys.argv) > 1 else '600519')
responses, items = fetch_news(keyword, 2)
batch = save_batch(query, keyword, responses, items)
output = Path('data/exports')
output.mkdir(parents=True, exist_ok=True)
data = export_all(batch['id'])
(output / f"batch_{batch['id']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k:v for k,v in batch.items() if k!='documents'}, ensure_ascii=True))
print('Saved documents:',len(batch['documents']))
