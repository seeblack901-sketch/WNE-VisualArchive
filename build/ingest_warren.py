#!/usr/bin/env python3
"""Ingest the Warren Commission Hearings into the Visual Archive text corpus.

Source: Project Gutenberg editions of the Warren Commission Hearings hosted on
the Internet Archive (identifier warrencommission4400xgut / 56190 / 57111).
These are US Government works - public domain.

One row in `articles` per volume, fully indexed in FTS5. Re-runnable: an
existing text_hash is skipped.
"""
import hashlib, json, os, sqlite3, sys, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path

VA = Path(r"M:\WNE\Visual_Archive")
DB = VA / "data" / "archive.sqlite3"
UA = "WNE-VisualArchive/3.0 (local research; public-domain text only)"

IDENTIFIERS = [
    "warrencommission44001gut", "warrencommission44002gut", "warrencommission44003gut",
    "warrencommission44004gut", "warrencommission44005gut", "warrencommission44006gut",
    "warrencommission44007gut", "warrencommission44008gut", "warrencommission44009gut",
    "warrencommission44010gut", "warrencommission44011gut", "warrencommission44012gut",
    "warrencommission57111gut", "warrencommission56190gut",
]


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def now():
    return datetime.now(timezone.utc).isoformat()


def strip_gutenberg(text):
    """Drop the Project Gutenberg header/footer boilerplate if present."""
    start = text.find("*** START OF THE PROJECT GUTENBERG EBOOK")
    if start >= 0:
        nl = text.find("\n", start)
        if nl > 0:
            text = text[nl + 1:]
    end = text.find("*** END OF THE PROJECT GUTENBERG EBOOK")
    if end >= 0:
        text = text[:end]
    return text.strip()


def main():
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    added = skipped = 0
    for ident in IDENTIFIERS:
        try:
            meta = json.loads(get(f"https://archive.org/metadata/{ident}"))
        except Exception as e:
            print("meta fail", ident, e); continue
        md = meta.get("metadata", {})
        title = md.get("title") or ident
        files = [f["name"] for f in meta.get("files", [])
                 if f["name"].endswith(".txt") and "8" not in f["name"][:12]]
        if not files:
            files = [f["name"] for f in meta.get("files", []) if f["name"].endswith(".txt")]
        if not files:
            print("no txt", ident); continue
        fname = sorted(files, key=len)[0]
        try:
            raw = get(f"https://archive.org/download/{ident}/{fname}", timeout=180).decode("utf-8", "replace")
        except Exception as e:
            print("download fail", ident, e); continue
        text = strip_gutenberg(raw)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        row = con.execute("SELECT id FROM articles WHERE text_hash=?", (digest,)).fetchone()
        if row:
            print("skip (existing)", ident, title[:60]); skipped += 1; continue
        aid = uuid.uuid4().hex
        cur = con.execute("""INSERT INTO articles(id,event_id,source_url,canonical_url,title,author,
                              publication,published_at,language,translation_status,text,text_hash,
                              wayback_url,recovered,extracted_at,rights_status,authenticity_lane)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (aid, "jfk", f"https://archive.org/details/{ident}",
                           f"https://archive.org/details/{ident}", title,
                           "President's Commission on the Assassination of President Kennedy",
                           "Warren Commission Hearings", "1964", "en", "none", text, digest,
                           "", 0, now(), "public-domain", "archive"))
        try:
            con.execute("INSERT INTO articles_fts(rowid,title,text,author) VALUES(?,?,?,?)",
                        (cur.lastrowid, title, text,
                         "President's Commission on the Assassination of President Kennedy"))
        except Exception as e:
            print("fts err", e)
        added += 1
        print(f"added {ident}: {len(text):,} chars  {title[:60]}")
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM articles WHERE event_id='jfk'").fetchone()[0]
    tot = con.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    print(f"\nadded {added}, skipped {skipped}; jfk articles now {n}, total {tot}")
    con.close()


if __name__ == "__main__":
    main()
