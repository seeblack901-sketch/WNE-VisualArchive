"""Build WNE Visual Archive derivatives for catalog records.

Standalone and safe: it works on a COPY of the database by default and never
touches the live service's data. Only thumbnails are fetched; original
archival files are never downloaded.

Usage:
    python tools/build_derivatives.py --query "Dealey Plaza Dallas 1963" --provider all
    python tools/build_derivatives.py --from-candidates
    python tools/build_derivatives.py --report
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import media_pipeline as mp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("WNE_ARCHIVE_DATA", str(ROOT / "data"))).resolve()
DB = DATA / "archive.sqlite3"
CACHE = DATA / "derivatives"


def copy_db(target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DB, target)
    for suffix in ("-wal", "-shm"):
        side = DB.with_name(DB.name + suffix)
        if side.exists():
            shutil.copy2(side, target.with_name(target.name + suffix))
    return target


def fetch_discovery(query: str, provider: str, limit: int, page: int):
    """Pull live catalog leads from the running service."""
    import urllib.parse
    import urllib.request
    base = os.environ.get("WNE_VA_BASE", "http://127.0.0.1:18904")
    params = urllib.parse.urlencode({"q": query, "provider": provider,
                                     "limit": limit, "page": page})
    url = "%s/api/discover?%s" % (base, params)
    req = urllib.request.Request(url, headers={"User-Agent": mp.USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def records_from_discovery(payload, collection: str = ""):
    out = []
    for item in payload.get("results") or []:
        provider_id = str(item.get("id", "")).split(":", 1)[0]
        media_type, reasons = mp.classify_media(item, provider_id)
        out.append({
            "record_id": item.get("id", ""),
            "provider": provider_id,
            "title": item.get("title", ""),
            "source_url": item.get("source_url", ""),
            "origin_url": item.get("preview_url", ""),
            "media_type": media_type,
            "rights": item.get("rights", "unknown"),
            "license": item.get("license", ""),
            "collection": collection,
            "_reasons": reasons,
        })
    return out


def records_from_candidates(db_path: Path, limit: int = 500):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, event_id, title, source_url, preview_url, media_type, rights, license "
            "FROM candidates WHERE preview_url!='' ORDER BY created_at DESC LIMIT ?",
            (limit,)).fetchall()
    finally:
        conn.close()
    out = []
    for row in rows:
        provider_id = str(row["id"]).split(":", 1)[0]
        media_type, reasons = mp.classify_media(dict(row), provider_id)
        out.append({
            "record_id": row["id"],
            "provider": provider_id,
            "title": row["title"],
            "source_url": row["source_url"],
            "origin_url": row["preview_url"],
            "media_type": media_type,
            "rights": row["rights"] or "unknown",
            "license": row["license"] or "",
            "collection": row["event_id"],
            "_reasons": reasons,
        })
    return out


def main():
    parser = argparse.ArgumentParser(description="Build Visual Archive derivatives.")
    parser.add_argument("--query", default="", help="Discovery query to pull leads for.")
    parser.add_argument("--provider", default="all", choices=["all", "smart"])
    parser.add_argument("--limit", type=int, default=60)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--from-candidates", action="store_true",
                        help="Build derivatives for already-saved candidates.")
    parser.add_argument("--report", action="store_true", help="Print pipeline stats and exit.")
    parser.add_argument("--live", action="store_true",
                        help="Write into the live database (default: a temp copy).")
    parser.add_argument("--collection", default="")
    args = parser.parse_args()

    if not DB.exists():
        print("No database at %s" % DB)
        return 1

    if args.report:
        mp.ensure_schema(DB)
        pipeline = mp.DerivativePipeline(DB, CACHE)
        print(json.dumps(pipeline.stats(), indent=2))
        return 0

    work_db = DB if args.live else copy_db(Path(tempfile.gettempdir()) / "va_deriv_build.sqlite3")
    mp.ensure_schema(work_db)
    pipeline = mp.DerivativePipeline(work_db, CACHE)

    records = []
    if args.from_candidates:
        records = records_from_candidates(DB, args.limit)
    elif args.query:
        payload = fetch_discovery(args.query, args.provider, args.limit, args.page)
        records = records_from_discovery(payload, args.collection)
    else:
        print("Need --query or --from-candidates (or --report).")
        return 1

    print("Records to process: %d" % len(records))
    started = time.time()
    tally = {"ready": 0, "failed": 0}
    by_qc = {}

    for index, record in enumerate(records, 1):
        result = pipeline.process(
            record["record_id"], record["origin_url"],
            collection=record["collection"], provider=record["provider"],
            title=record["title"], source_url=record["source_url"],
            rights=record["rights"], license=record["license"],
            media_type=record["media_type"])
        status = result.get("status")
        tally[status] = tally.get(status, 0) + 1
        if status == "ready":
            state = result.get("qc_state")
            by_qc[state] = by_qc.get(state, 0) + 1
        if index % 5 == 0 or status == "failed":
            print("  [%3d/%3d] %-8s %-12s %s" % (
                index, len(records), status,
                result.get("qc_state") or result.get("error", ""),
                (record["title"] or "")[:52]))

    elapsed = time.time() - started
    print("\nDone in %.1fs" % elapsed)
    print("  ready:   %d" % tally.get("ready", 0))
    print("  failed:  %d" % tally.get("failed", 0))
    print("  by qc:   %s" % json.dumps(by_qc))
    print("  stats:   %s" % json.dumps(pipeline.stats()))
    if not args.live:
        print("\nWrote to a temporary copy. Re-run with --live to persist into the app database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
