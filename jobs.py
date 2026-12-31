"""WNE Visual Archive — processing job queue (Phase 2).

A small durable job table in SQLite plus an in-process worker thread.
Jobs are created by the API and claimed by the worker (or run inline when a
caller asks for immediate execution). Each job records kind, payload, status,
progress, result and error, so long-running work is observable and jobs that
were running when the process died are re-queued on the next startup.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import traceback
import uuid
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',   -- queued | running | done | failed
  payload TEXT NOT NULL DEFAULT '{}',
  result TEXT NOT NULL DEFAULT '',
  error TEXT NOT NULL DEFAULT '',
  progress REAL NOT NULL DEFAULT 0,
  attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT,
  started_at TEXT,
  finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, created_at);
"""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect(db):
    con = sqlite3.connect(str(db), timeout=30)
    con.row_factory = sqlite3.Row
    return con


def ensure_schema(db):
    con = _connect(db)
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()


def _decode(row):
    if row is None:
        return None
    d = dict(row)
    try:
        d['payload'] = json.loads(d.get('payload') or '{}')
    except (TypeError, ValueError):
        d['payload'] = {}
    raw = d.get('result')
    if raw:
        try:
            d['result'] = json.loads(raw)
        except (TypeError, ValueError):
            pass
    else:
        d['result'] = None
    return d


def enqueue(db, kind, payload=None):
    jid = uuid.uuid4().hex
    con = _connect(db)
    try:
        con.execute("INSERT INTO jobs(id,kind,status,payload,created_at) VALUES(?,?,?,?,?)",
                    (jid, kind, 'queued', json.dumps(payload or {}), _now()))
        con.commit()
    finally:
        con.close()
    return jid


def get(db, jid):
    con = _connect(db)
    try:
        return _decode(con.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    finally:
        con.close()


def list_jobs(db, status=None, kind=None, limit=50):
    limit = max(1, min(int(limit or 50), 200))
    where, params = [], []
    if status:
        where.append('status=?'); params.append(status)
    if kind:
        where.append('kind=?'); params.append(kind)
    sql = 'SELECT * FROM jobs'
    if where:
        sql += ' WHERE ' + ' AND '.join(where)
    sql += ' ORDER BY created_at DESC LIMIT ?'
    params.append(limit)
    con = _connect(db)
    try:
        return [_decode(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


def counts(db):
    con = _connect(db)
    try:
        rows = con.execute("SELECT status, COUNT(*) AS n FROM jobs GROUP BY status").fetchall()
        return {r['status']: r['n'] for r in rows}
    finally:
        con.close()


def claim_next(db):
    """Atomically move one queued job to running and return it (or None)."""
    con = _connect(db)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
        if not row:
            con.commit()
            return None
        con.execute("UPDATE jobs SET status='running', started_at=?, attempts=attempts+1 WHERE id=?",
                    (_now(), row['id']))
        con.commit()
        d = _decode(row)
        d['status'] = 'running'
        return d
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _set_progress(db, jid, value):
    try:
        con = _connect(db)
        try:
            con.execute("UPDATE jobs SET progress=? WHERE id=?", (float(value), jid))
            con.commit()
        finally:
            con.close()
    except sqlite3.Error:
        pass


def _finish(db, jid, status, result=None, error=''):
    con = _connect(db)
    try:
        con.execute("UPDATE jobs SET status=?, result=?, error=?, finished_at=?, progress=? WHERE id=?",
                    (status, json.dumps(result) if result is not None else '',
                     (error or '')[:2000], _now(), 1.0 if status == 'done' else 0.0, jid))
        con.commit()
    finally:
        con.close()


def claim_specific(db, jid):
    """Claim one specific queued job (used by run_now)."""
    con = _connect(db)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if not row or row['status'] != 'queued':
            con.commit()
            return None
        con.execute("UPDATE jobs SET status='running', started_at=?, attempts=attempts+1 WHERE id=?",
                    (_now(), jid))
        con.commit()
        d = _decode(row)
        d['status'] = 'running'
        return d
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def run_job(db, job, handlers):
    """Execute a claimed job through its registered handler."""
    kind = job.get('kind')
    handler = (handlers or {}).get(kind)
    if handler is None:
        _finish(db, job['id'], 'failed', error='Unknown job kind: %s' % kind)
        return
    jid = job['id']

    def progress(value):
        _set_progress(db, jid, value)

    try:
        result = handler(job.get('payload') or {}, progress)
        _finish(db, jid, 'done', result if isinstance(result, dict) else {'value': result})
    except Exception as exc:  # noqa: BLE001 - job errors must be recorded, not raised
        tb = traceback.format_exc(limit=4)
        _finish(db, jid, 'failed', error='%s: %s\n%s' % (type(exc).__name__, exc, tb[-900:]))


def recover_running(db):
    """Jobs left 'running' by a previous process are returned to the queue."""
    con = _connect(db)
    try:
        n = con.execute("UPDATE jobs SET status='queued', error='requeued after restart' "
                        "WHERE status='running'").rowcount
        con.commit()
        return n
    finally:
        con.close()


_WORKER = {'thread': None, 'stop': None, 'db': None}


def start_worker(db, handlers, interval=1.5):
    """Start the background worker thread once per process. Returns True if started."""
    t = _WORKER.get('thread')
    if t is not None and t.is_alive():
        return False
    recover_running(db)
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                job = claim_next(db)
            except Exception:
                job = None
            if job:
                try:
                    run_job(db, job, handlers)
                except Exception:
                    pass
                continue
            stop.wait(interval)

    t = threading.Thread(target=loop, name='wne-job-worker', daemon=True)
    t.start()
    _WORKER.update(thread=t, stop=stop, db=str(db))
    return True


def stop_worker(timeout=3.0):
    stop = _WORKER.get('stop')
    t = _WORKER.get('thread')
    if stop is not None:
        stop.set()
    if t is not None:
        t.join(timeout=timeout)
    _WORKER.update(thread=None, stop=None, db=None)
    return True
