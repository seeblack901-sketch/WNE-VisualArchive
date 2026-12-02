#!/usr/bin/env python3
"""Seed the case-record index. Idempotent: re-running updates rows in place."""
import json, sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import connect, now, init_case_records, _source_url
from case_records_data import CASE_RECORDS

def main():
    init_case_records()
    with connect() as con:
        n = 0
        for r in CASE_RECORDS:
            row = con.execute('SELECT id FROM case_records WHERE name=? AND event_id=?',
                              (r['name'], r['event_id'])).fetchone()
            cid = row['id'] if row else uuid.uuid4().hex
            con.execute("""INSERT INTO case_records(id,event_id,name,years,y0,y1,actors,what_happened,
                           israel_connection,status,source,source_url,note,created_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                           ON CONFLICT(id) DO UPDATE SET
                             years=excluded.years,y0=excluded.y0,y1=excluded.y1,actors=excluded.actors,
                             what_happened=excluded.what_happened,israel_connection=excluded.israel_connection,
                             status=excluded.status,source=excluded.source,source_url=excluded.source_url,
                             note=excluded.note""",
                        (cid, r['event_id'], r['name'], r['years'], r['y0'], r['y1'],
                         r['actors'], r['what'], r['israel'], r['status'], r['source'],
                         _source_url(r['source']), r.get('note', ''), now()))
            n += 1
        total = con.execute('SELECT COUNT(*) FROM case_records').fetchone()[0]
    print(f'seeded/updated {n} case records; table now holds {total}')

if __name__ == '__main__':
    main()
