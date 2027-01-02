"""WNE Cite — evidence-grade citation objects (2026-12-31).

Every citable entity gets a stable `wne:va:<kind>:<id>` citation id and a
formatted citation block (Chicago / MLA / APA / WNE script / credit line /
permalink).  `cite_checks` stores the latest verification of a citation's
source URL (verified / dead / error / no-url).

Citation id kinds:
  p  photo derivative (media_derivatives)     lp local curated pick (JSON)
  v  video (videos)                           k  video keyframe
  q  quote                                    a  article / document
  c  claim                                    cr case record
  nx nexus event                              cs contact sheet      d image desk derivative
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS cite_checks (
  cite_id TEXT PRIMARY KEY,
  url TEXT NOT NULL DEFAULT '',
  checked_at TEXT,
  status TEXT NOT NULL DEFAULT '',      -- verified | dead | error | no-url
  http_status INTEGER,
  detail TEXT NOT NULL DEFAULT '',
  snapshot_url TEXT NOT NULL DEFAULT ''
);
"""

CITE_RE = re.compile(r"^wne:va:(p|lp|v|k|q|a|c|cr|nx|cs|d):(.+)$")

KIND_NAMES = {"p": "photo", "lp": "photo", "v": "video", "k": "keyframe", "q": "quote",
              "a": "article", "c": "claim", "cr": "case record", "nx": "nexus event",
              "cs": "contact sheet", "d": "desk derivative"}


def now():
    return datetime.now(timezone.utc).isoformat()


def ensure_schema(db):
    con = sqlite3.connect(str(db), timeout=30)
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()


def parse_cite_id(cid):
    m = CITE_RE.match(cid or "")
    return (m.group(1), m.group(2)) if m else (None, None)


def make_id(kind, raw):
    return "wne:va:%s:%s" % (kind, raw)


def short_code(cid):
    kind, raw = parse_cite_id(cid)
    return "%s-%s" % (kind or "x", (raw or "")[:8])


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _year(c):
    d = str(c.get("date") or "")
    m = re.search(r"(1[89]\d\d|20\d\d)", d)
    if m:
        return m.group(1)
    y = c.get("event_year")
    return str(y) if y else "n.d."


def format_chicago(c):
    title = _clean(c.get("title")) or "Untitled"
    creator = _clean(c.get("creator"))
    head = ('%s. ' % creator) if creator else ""
    ev = _clean(c.get("event_name"))
    s = '%s"%s." ' % (head, title)
    if ev:
        s += ev + ", "
    s += "%s. " % _year(c)
    s += "WNE Visual Archive. "
    src = c.get("source_url") or c.get("permalink") or ""
    if src:
        s += src + ". "
    lic = _clean(c.get("license") or c.get("rights") or "")
    if lic and lic.lower() != "unknown":
        s += "Rights: %s. " % lic
    s += "Accessed %s." % (str(c.get("retrieved") or "")[:10] or "n.d.")
    return re.sub(r"\s+", " ", s).strip()


def format_mla(c):
    title = _clean(c.get("title")) or "Untitled"
    creator = _clean(c.get("creator"))
    head = ('%s. ' % creator) if creator else ""
    ev = _clean(c.get("event_name")) or "WNE Visual Archive"
    s = '%s"%s." %s, %s, WNE Visual Archive, %s. Accessed %s.' % (
        head, title, ev, _year(c), c.get("permalink") or "", str(c.get("retrieved") or "")[:10])
    return re.sub(r"\s+", " ", s).strip()


def format_apa(c):
    title = _clean(c.get("title")) or "Untitled"
    creator = _clean(c.get("creator")) or ("WNE Visual Archive" if not c.get("creator") else "")
    ev = _clean(c.get("event_name"))
    kind = c.get("kind") or "item"
    s = "%s. (%s). %s [%s]. %sWNE Visual Archive. %s" % (
        creator or title, _year(c), title, kind, (ev + ". ") if ev else "", c.get("permalink") or "")
    return re.sub(r"\s+", " ", s).strip()


def format_wne(c):
    ev = c.get("event_id") or "wne"
    return '[WNE-VA %s %s "%s"]' % (ev, short_code(c.get("id") or ""), _clean(c.get("title"))[:70])


def credit_line(c):
    parts = []
    if _clean(c.get("creator")):
        parts.append(_clean(c.get("creator")))
    elif _clean(c.get("source_name")):
        parts.append(_clean(c.get("source_name")))
    lic = _clean(c.get("license") or c.get("rights") or "")
    if lic:
        parts.append(lic)
    parts.append("WNE Visual Archive " + short_code(c.get("id") or ""))
    return " / ".join(parts)


def formats(c):
    return {"chicago": format_chicago(c), "mla": format_mla(c), "apa": format_apa(c),
            "wne": format_wne(c), "credit": credit_line(c),
            "permalink": c.get("permalink") or ""}
