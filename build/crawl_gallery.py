#!/usr/bin/env python3
"""
Gallery crawler - relevance-gated.

The first pass accepted whatever Discovery's keyword score allowed, which put
"Rider's Washington guide book" and "Funeral of Chief of Police W. J. Biggy"
into the government-influence gallery. Keyword matching is a recall tool, not a
relevance test.

This version adds the missing gate: a candidate's TITLE must match the event's
expected subject vocabulary. Terms come from three places, in priority order:
  1. hand-curated iconic subjects per event (from the research pass)
  2. the nexus workbook's event name and primary_research_angle
  3. the workbook's People & Entities for that event

Everything else still applies: the app's rule set (media_pipeline), the QC gate,
perceptual near-duplicate collapse, thumbnail-only fetching, and a courtesy gap
per host.

Resumable. Derivatives are keyed by source URL, so a re-run skips work already
done. Progress is written to a log file.
"""
import hashlib, json, os, re, sqlite3, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

VA = Path(r"M:\WNE\Visual_Archive")
sys.path.insert(0, str(VA))
import media_pipeline as mp

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

APP = "http://127.0.0.1:18904"
DB = VA / "data" / "archive.sqlite3"
CACHE = VA / "data" / "derivatives"
LOG = VA / "ops" / "crawl.log"
TARGETS = 6
ACCEPT_QC = {"pass", "warn"}

# --- stop words that match everything and mean nothing ------------------------
STOP = set("""a an the of and or in on at to for with by from as is was were be been being
this that these those his her their its our your my new old more most other some such no not
only own same so than too very can will just don should now about into over after before
between during under above below up down out off again further once here there when where
why how all any both each few nor own too s t don ll re ve d m o y ain aren couldn didn doesn
had has have having what which who whom because while against among""".split())


def log(msg):
    line = f"{time.strftime('%H:%M:%S')}  {msg}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def tokens(text):
    words = re.findall(r"[A-Za-z][A-Za-z'&-]{2,}", (text or "").lower())
    return [w for w in words if w not in STOP and len(w) > 2]


def build_vocab(seed):
    """Distinctive terms a title must contain to count as this event."""
    if isinstance(seed, (list, tuple, set)):
        return sorted({str(x).lower() for x in seed if str(x).strip()})
    return sorted(set(tokens(seed)))


def title_matches(title, vocab, required):
    t = " ".join(tokens(title))
    if not t:
        return False
    if required:
        return all(r in t for r in required)
    hits = sum(1 for v in vocab if v in t)
    return hits >= 2


def discover(event_id, query, limit=14):
    q = urllib.parse.quote(query)
    url = (f"{APP}/api/discover?q={q}&provider=smart&limit={limit}&page=1"
           f"&event_id={event_id}&min_score=1.5")
    try:
        with urllib.request.urlopen(url, timeout=150) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        log(f"    discover HTTP {e.code}")
    except Exception as e:
        log(f"    discover failed: {type(e).__name__}")
    return {}


def already_done(url):
    rid = hashlib.sha1(url.encode()).hexdigest()[:16]
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    row = con.execute("""SELECT id, qc_state, status FROM media_derivatives
                          WHERE id=?""", (rid,)).fetchone()
    con.close()
    return row


def main():
    seeds = json.loads(Path(__file__).with_name("crawl_seeds.json").read_text(encoding="utf-8"))
    mp.ensure_schema(DB)
    pipeline = mp.DerivativePipeline(DB, CACHE)

    for event_id, spec in seeds.items():
        vocab = build_vocab(spec.get("vocab", ""))
        required = [r.lower() for r in spec.get("required", [])]
        queries = spec.get("queries", [])
        log(f"=== {event_id} === vocab={vocab[:6]} required={required}")
        accepted = 0
        seen = set()
        for query in queries:
            if accepted >= TARGETS:
                break
            log(f"  query: {query}")
            data = discover(event_id, query)
            results = data.get("results") or []
            if not results:
                log("    (no results)")
                continue
            for entry in results:
                if accepted >= TARGETS:
                    break
                src = entry.get("source_url") or ""
                title = entry.get("title") or ""
                if not src or src in seen:
                    continue
                seen.add(src)
                if not title_matches(title, vocab, required):
                    continue
                provider = (entry.get("provider_id") or entry.get("provider") or "").lower()
                kind, _ = mp.classify_media(entry, provider)
                if kind != "image":
                    continue
                rid = hashlib.sha1(src.encode()).hexdigest()[:16]
                prev = already_done(src)
                if prev and prev["status"] == "ready" and prev["qc_state"] in ACCEPT_QC:
                    accepted += 1
                    log(f"    = {title[:46]} (already built)")
                    continue
                try:
                    res = pipeline.process(
                        rid, entry.get("preview_url") or src,
                        collection=event_id, provider=provider, title=title[:180],
                        source_url=src,
                        rights=entry.get("rights") or entry.get("license") or "unknown",
                        license=entry.get("license") or "", media_type="image",
                        width=mp.HERO_WIDTH)
                except Exception as e:
                    log(f"    process error: {type(e).__name__}: {e}")
                    continue
                if res.get("status") != "ready":
                    log(f"    x {title[:46]}: {res.get('error') or res.get('status')}")
                    continue
                qc = res.get("qc_state")
                if qc not in ACCEPT_QC:
                    log(f"    x {title[:46]}: qc={qc}")
                    continue
                dup = pipeline.find_near_duplicates(res.get("phash"), res.get("dhash"))
                # exclude this row itself: process() has already written it
                if isinstance(dup, list):
                    dup = [d for d in dup if d.get('id') != res.get('id')]
                elif dup and dup == res.get("id"):
                    dup = []
                if dup:
                    log(f"    x {title[:46]}: near-duplicate of {str(dup)[:56]}")
                    continue
                accepted += 1
                log(f"    + [{qc}] {res.get('width')}x{res.get('height')} s={res.get('sharpness',0):.0f}  {title[:46]}")
        log(f"  -> {accepted} for {event_id}")


if __name__ == "__main__":
    main()
