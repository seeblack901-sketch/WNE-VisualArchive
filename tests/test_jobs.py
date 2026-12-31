"""Processing job queue: enqueue, claim, run, fail, recover after restart."""
import sqlite3

import jobs


def _db(tmp_path):
    db = tmp_path / "jobs.sqlite3"
    jobs.ensure_schema(db)
    return db


def test_enqueue_and_claim(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "demo", {"x": 1})
    job = jobs.get(db, jid)
    assert job["status"] == "queued" and job["payload"] == {"x": 1}
    claimed = jobs.claim_next(db)
    assert claimed["id"] == jid and claimed["status"] == "running"
    assert jobs.claim_next(db) is None


def test_run_job_success_marks_done(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "echo", {"n": 2})
    handlers = {"echo": lambda payload, progress: (progress(0.5), {"echo": payload["n"] * 2})[1]}
    jobs.run_job(db, jobs.claim_next(db), handlers)
    job = jobs.get(db, jid)
    assert job["status"] == "done" and job["result"] == {"echo": 4}
    assert job["progress"] == 1.0


def test_run_job_failure_is_recorded(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "boom", {})

    def boom(payload, progress):
        raise RuntimeError("kaboom")

    jobs.run_job(db, jobs.claim_next(db), {"boom": boom})
    job = jobs.get(db, jid)
    assert job["status"] == "failed" and "kaboom" in job["error"]


def test_unknown_kind_fails_cleanly(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "missing", {})
    jobs.run_job(db, jobs.claim_next(db), {})
    job = jobs.get(db, jid)
    assert job["status"] == "failed" and "Unknown job kind" in job["error"]


def test_recover_running_after_restart(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "demo", {})
    jobs.claim_next(db)  # simulate crash while running
    assert jobs.get(db, jid)["status"] == "running"
    n = jobs.recover_running(db)
    assert n == 1 and jobs.get(db, jid)["status"] == "queued"


def test_claim_specific_only_claims_queued(tmp_path):
    db = _db(tmp_path)
    jid = jobs.enqueue(db, "demo", {})
    first = jobs.claim_specific(db, jid)
    assert first and first["id"] == jid
    assert jobs.claim_specific(db, jid) is None
