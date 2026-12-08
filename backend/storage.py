import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .collector import clean_text, canonical_url, SOURCE_URL

ROOT = Path(__file__).resolve().parent.parent


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def db_path():
    return Path(os.environ.get('STOCKLENS_DB', str(ROOT / 'data' / 'stocklens.sqlite3')))


@contextmanager
def connection():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS batches (
          id INTEGER PRIMARY KEY, query TEXT, keyword TEXT, fetched_at TEXT,
          received INTEGER, inserted INTEGER, duplicates INTEGER, invalid INTEGER, response_json TEXT);
        CREATE TABLE IF NOT EXISTS documents (
          id INTEGER PRIMARY KEY, source TEXT, source_id TEXT, url TEXT UNIQUE,
          title TEXT, content TEXT, media TEXT, published_at TEXT, fetched_at TEXT,
          raw_title TEXT, raw_content TEXT, raw_json TEXT, content_hash TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS observations (
          batch_id INTEGER REFERENCES batches(id), ordinal INTEGER,
          document_id INTEGER REFERENCES documents(id), disposition TEXT, raw_json TEXT,
          PRIMARY KEY(batch_id, ordinal));
        CREATE INDEX IF NOT EXISTS idx_published ON documents(published_at);
        ''')
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def save_batch(query, keyword, responses, items):
    fetched_at = now()
    inserted = duplicates = invalid = 0
    with connection() as db:
        batch_id = db.execute('INSERT INTO batches(query,keyword,fetched_at,response_json) VALUES(?,?,?,?)',
                              (query, keyword, fetched_at, json.dumps(responses, ensure_ascii=False))).lastrowid
        for ordinal, raw in enumerate(items):
            raw_json = json.dumps(raw, ensure_ascii=False)
            title, content = clean_text(raw.get('title')), clean_text(raw.get('content'))
            url = canonical_url(raw.get('url', ''))
            if not title or not content or not url:
                invalid += 1
                db.execute('INSERT INTO observations VALUES(?,?,?,?,?)', (batch_id, ordinal, None, 'invalid', raw_json))
                continue
            # Exact content after whitespace/case normalization catches syndicated excerpts.
            fingerprint = hashlib.sha256(''.join(content.casefold().split()).encode()).hexdigest()
            existing = db.execute('SELECT id FROM documents WHERE url=? OR content_hash=? ORDER BY id LIMIT 1', (url, fingerprint)).fetchone()
            if existing:
                document_id = existing['id']
                duplicates += 1
                disposition = 'duplicate'
            else:
                document_id = db.execute('''INSERT INTO documents
                    (source,source_id,url,title,content,media,published_at,fetched_at,raw_title,raw_content,raw_json,content_hash)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                    ('东方财富财经搜索', str(raw.get('code', '')), url, title, content,
                     clean_text(raw.get('mediaName')), str(raw.get('date', '')), fetched_at,
                     str(raw.get('title', '')), str(raw.get('content', '')), raw_json, fingerprint)).lastrowid
                inserted += 1
                disposition = 'inserted'
            db.execute('INSERT INTO observations VALUES(?,?,?,?,?)', (batch_id, ordinal, document_id, disposition, raw_json))
        db.execute('UPDATE batches SET received=?,inserted=?,duplicates=?,invalid=? WHERE id=?',
                   (len(items), inserted, duplicates, invalid, batch_id))
    return get_batch(batch_id)


def get_batch(batch_id=None):
    with connection() as db:
        if batch_id is None:
            row = db.execute('SELECT * FROM batches ORDER BY id DESC LIMIT 1').fetchone()
        else:
            row = db.execute('SELECT * FROM batches WHERE id=?', (batch_id,)).fetchone()
        if not row:
            return None
        batch = dict(row)
        batch.pop('response_json')
        rows = db.execute('''SELECT d.*, MIN(o.ordinal) AS ordinal FROM documents d
            JOIN observations o ON o.document_id=d.id WHERE o.batch_id=? GROUP BY d.id
            ORDER BY d.published_at DESC, d.id DESC''', (batch['id'],)).fetchall()
        documents = []
        for r in rows:
            d = dict(r)
            d['raw'] = json.loads(d.pop('raw_json'))
            documents.append(d)
        batch['documents'] = documents
        batch['source_url'] = SOURCE_URL
        batch['text_scope'] = '新闻标题与搜索摘要，非文章全文'
        return batch


def export_all(batch_id):
    batch = get_batch(batch_id)
    if not batch:
        return None
    with connection() as db:
        batch['responses'] = json.loads(db.execute('SELECT response_json FROM batches WHERE id=?', (batch_id,)).fetchone()[0])
        batch['observations'] = [dict(r) for r in db.execute('SELECT * FROM observations WHERE batch_id=? ORDER BY ordinal', (batch_id,))]
        for o in batch['observations']:
            o['raw'] = json.loads(o.pop('raw_json'))
    return batch


def recent_batches():
    with connection() as db:
        return [dict(r) for r in db.execute('SELECT id,query,keyword,fetched_at,received,inserted,duplicates,invalid FROM batches ORDER BY id DESC LIMIT 20')]
