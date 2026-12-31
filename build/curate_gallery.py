#!/usr/bin/env python3
"""Gallery curation pass (2026-12-31).

The Commons harvest showed "QC pass" is not "good picture": page scans, floor
plans, modern snapshots, tiny crops and near-duplicates slipped through because
numpy was missing in the container (sharpness -> 0) and QC alone has no taste.

This pass, per ready media_derivatives row that belongs to a gallery:
  * re-measures sharpness on the derivative (needs numpy in the image),
  * re-runs assess_quality with the measured value (low-res/soft now quarantine),
  * runs media_pipeline.curate_candidate -> pick / rejected (+ reasons, score),
  * collapses near-duplicates per event (dhash/phash Hamming + normalised title),
  * writes gallery_state / gallery_score / gallery_reasons to the DB.

    python build/curate_gallery.py            # dry run (prints the plan)
    python build/curate_gallery.py --apply    # writes the DB
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

VA = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("WNE_ARCHIVE_DATA", str(VA / "data")))
DB = DATA / "archive.sqlite3"
sys.path.insert(0, str(VA))

import media_pipeline as mp  # noqa: E402
from PIL import Image  # noqa: E402

MANUAL_REJECT_CONTAINS = (
    "girl hugging her dog",          # counterculture: unrelated Commons find
    "campisi's egyptian restaurant", # random restaurant photo in the JFK category
    "adobe audition waveform",       # screen capture, not a photograph
    "bell & howell",                 # product photos of the camera, not the event
    "hebron",                        # unrelated Hebron street photos in the Pollard category
    "21-12-",                        # Texas Historical Commission plaque series
    "annotated",                     # an annotated diagram, not a clean photo
)
QUOTA_PER_EVENT = 24


def ensure_columns(con):
    cols = {r[1] for r in con.execute("PRAGMA table_info(media_derivatives)")}
    for col, ddl in (("gallery_state", "TEXT NOT NULL DEFAULT ''"),
                     ("gallery_score", "REAL NOT NULL DEFAULT 0"),
                     ("gallery_reasons", "TEXT NOT NULL DEFAULT ''")):
        if col not in cols:
            con.execute("ALTER TABLE media_derivatives ADD COLUMN %s %s" % (col, ddl))
    con.commit()


def file_map(con):
    out = {}
    for r in con.execute("SELECT derivative_id, width, format, path FROM media_derivative_files"):
        out.setdefault(r[0], []).append((r[1] or 0, r[2] or "webp", r[3] or ""))
    return out


def pick_file(files, data_dir):
    if not files:
        return None
    fs = sorted(files)
    w, fmt, rel = next(((x[0], x[1], x[2]) for x in fs if x[0] == 640), fs[-1])
    p = data_dir / rel if rel.startswith("derivatives/") else data_dir / "derivatives" / rel.split("/")[-2] / ("%d.%s" % (w, fmt))
    return p if p.is_file() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(str(DB), timeout=30)
    con.row_factory = sqlite3.Row
    ensure_columns(con)
    years = {r["id"]: r["year"] for r in con.execute("SELECT id, year FROM events")}
    files = file_map(con)
    rows = con.execute("""SELECT id, collection, provider, title, width, height, bytes, sharpness,
                                 qc_state, phash, dhash, gallery_state
                          FROM media_derivatives
                          WHERE status='ready' AND collection IS NOT NULL AND collection != ''""").fetchall()

    measured = {}
    missing = 0
    for r in rows:
        p = pick_file(files.get(r["id"], []), DATA)
        if not p:
            missing += 1
            measured[r["id"]] = {"err": "no_file"}
            continue
        try:
            with Image.open(p) as im:
                im = im.convert("RGB")
                sharp = mp.sharpness(im)
                white, ink = mp.white_ink_fraction(im)
            qc_state, qc_reasons = mp.assess_quality(r["width"] or 0, r["height"] or 0, r["bytes"] or p.stat().st_size,
                                                    sharp, r["phash"] or "", r["dhash"] or "")
            measured[r["id"]] = {"sharp": sharp, "white": white, "ink": ink, "qc_state": qc_state,
                                 "qc_reasons": qc_reasons, "bytes": r["bytes"] or p.stat().st_size}
        except Exception as exc:  # noqa: BLE001
            measured[r["id"]] = {"err": "decode:%s" % type(exc).__name__}

    # --- 1. rule-based candidate decision -----------------------------------
    cand = {}
    for r in rows:
        m = measured[r["id"]]
        ev = (r["collection"] or "").split("/")[0]
        title = r["title"] or ""
        if m.get("err"):
            cand[r["id"]] = {"state": "rejected", "score": 0, "reasons": [m["err"]], "event": ev}
            continue
        cur = mp.curate_candidate(title, r["width"] or 0, r["height"] or 0, m["sharp"], m["white"], m["ink"], years.get(ev))
        reasons = list(cur["reasons"])
        if m["qc_state"] == "quarantine":
            reasons.append("qc_quarantine:" + ",".join(m["qc_reasons"])[:80])
        tl = title.lower()
        if any(x in tl for x in MANUAL_REJECT_CONTAINS):
            reasons.append("manual")
        cand[r["id"]] = {"state": "rejected" if reasons else "pick", "score": cur["score"],
                         "reasons": reasons, "event": ev, "title": title,
                         "phash": r["phash"] or "", "dhash": r["dhash"] or "",
                         "nt": mp.norm_title(title), "w": r["width"] or 0, "h": r["height"] or 0,
                         "file_w": (r["width"] or 0)}

    # --- 2. per-event duplicate collapse + quota ----------------------------
    by_event = {}
    for rid, c in cand.items():
        by_event.setdefault(c["event"], []).append(rid)

    for ev, ids in by_event.items():
        pool = sorted([i for i in ids if cand[i]["state"] == "pick"],
                      key=lambda i: -cand[i]["score"])
        kept = []
        for i in pool:
            c = cand[i]
            dup_of = None
            for k in kept:
                kc = cand[k]
                if c["nt"] and c["nt"] == kc["nt"]:
                    dup_of = (k, "title"); break
                if c["phash"] and kc["phash"] and mp.hamming_hex(c["phash"], kc["phash"]) <= 10:
                    dup_of = (k, "phash"); break
                if c["dhash"] and kc["dhash"] and mp.hamming_hex(c["dhash"], kc["dhash"]) <= 8:
                    dup_of = (k, "dhash"); break
            if dup_of:
                c["state"] = "rejected"
                c["reasons"].append("duplicate:%s:%s" % (dup_of[1], dup_of[0][:8]))
                continue
            if len(kept) >= QUOTA_PER_EVENT:
                c["state"] = "rejected"
                c["reasons"].append("over_quota:%d" % QUOTA_PER_EVENT)
                continue
            kept.append(i)

    # --- 3. report -----------------------------------------------------------
    if not args.quiet:
        for ev in sorted(by_event):
            ids = by_event[ev]
            picks = [i for i in ids if cand[i]["state"] == "pick"]
            rej = [i for i in ids if cand[i]["state"] != "pick"]
            reasons = {}
            for i in rej:
                for x in cand[i]["reasons"]:
                    k = x.split(":")[0]
                    reasons[k] = reasons.get(k, 0) + 1
            print("== %-16s total %3d  pick %2d  rejected %2d  %s" % (ev, len(ids), len(picks), len(rej), reasons))
            if not args.quiet:
                for i in sorted(picks, key=lambda x: -cand[x]["score"]):
                    c = cand[i]
                    print("     + %6.0f  %4dx%-4d  %s" % (c["score"], c["w"], c["h"], c["title"][:78]))
        print("\nfiles missing:", missing)

    # --- 4. write ---------------------------------------------------------------
    if args.apply:
        for r in rows:
            rid = r["id"]
            c = cand[rid]
            m = measured[rid]
            if m.get("err"):
                con.execute("UPDATE media_derivatives SET gallery_state='rejected', gallery_score=0, gallery_reasons=? WHERE id=?",
                            (json.dumps(c["reasons"]), rid))
                continue
            con.execute("""UPDATE media_derivatives SET sharpness=?, qc_state=?, qc_reasons=?,
                           gallery_state=?, gallery_score=?, gallery_reasons=? WHERE id=?""",
                        (m["sharp"], m["qc_state"], json.dumps(m["qc_reasons"]),
                         c["state"], c["score"], json.dumps(c["reasons"]), rid))
        con.commit()
        n_pick = sum(1 for c in cand.values() if c["state"] == "pick")
        print("APPLIED: %d rows updated, %d picked, %d rejected" % (len(rows), n_pick, len(rows) - n_pick))
    else:
        print("\n(dry run – nothing written; add --apply)")
    con.close()


if __name__ == "__main__":
    main()
