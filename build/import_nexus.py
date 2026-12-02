#!/usr/bin/env python3
"""
Import the WNE nexus workbook into the Visual Archive.

Sheets:
  200+ Events         -> nexus_events   (230 rows: region, name, year, research angle, status, tier)
  People & Entities   -> nexus_nodes    (93 rows)
  Nexus Relationships -> nexus_edges    (47 rows)
  Source Claims       -> nexus_claims   (9 rows, each with an evidence label and a URL)
  Research Tracker    -> nexus_tracker  (200 rows: which record classes exist per event)

Also maps workbook events onto the archive's own 67 event ids where they clearly
refer to the same investigation, so galleries, cases and the nexus join.
"""
import json, os, re, sqlite3, sys
from pathlib import Path

VA = Path(r"M:\WNE\Visual_Archive")
sys.path.insert(0, str(VA))
from app import connect, now, init_case_records, _source_url

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

XLSX = json.load(open(r"C:\Users\skylerdt\Documents\Default Project\nexus_xlsx.json", encoding="utf-8"))

# ---- workbook event name -> WNE event id --------------------------------------
NAME_TO_WNE = {
    "JFK assassination": "jfk", "Warren Commission": "jfk", "Zapruder film / JFK evidence": "jfk",
    "MLK assassination": "mlk", "RFK assassination": "rfk", "RFK campaign / Israel policy": "rfk",
    "RFK–Feinberg FBI name check": "rfk",
    "Iran-Contra affair": "iran-contra", "Iran-Contra independent counsel": "iran-contra",
    "Iran-Contra international arms networks": "iran-contra",
    "NUMEC / Apollo uranium investigation": "numec",
    "JFK–Dimona / U.S.–Israel nuclear inspections conflict": "numec",
    "Jonathan Pollard espionage case": "pollard",
    "Rafi Eitan / LAKAM and Pollard": "pollard",
    "AIPAC classified-information cases": "aipac-franklin",
    "AIPAC formation and AZC transition": "aipac-campaign",
    "American Zionist Council FARA investigation": "aipac-campaign",
    "Aaron Weisberg / AIPAC predecessor funding": "aipac-campaign",
    "USS Liberty attack": "uss-liberty",
    "Meyer Lansky / Israel-related networks": "meyer-lansky",
    "Watergate": "watergate", "9/11 intelligence failures": "gwot", "9/11 international networks": "gwot",
    "Patriot Act": "gwot", "Post-9/11 warrantless surveillance": "gwot",
    "Church Committee": "mlk", "FBI surveillance of civil-rights groups": "mlk",
    "Operation Mongoose": "mlk", "Operation Northwoods": "gwot",
    "Operation Gladio": "numec", "Israeli military-technology transfer investigations": "israel-china",
    "Israeli nuclear ambiguity": "numec", "Israeli nuclear ambiguity ": "numec",
    "Samson Option": "numec", "Abraham Feinberg nuclear fundraising network": "numec",
    "Angleton–Israeli intelligence liaison": "numec",
    "CIA mail-intercept program / Mail Cover": "numec",
    "LAKAM economic-espionage network": "pollard",
    "Iran Air Flight 655": "americans-killed", "Iran Air 655": "americans-killed",
    "C.D. Jackson / U.S. Zionist media networks": "media-influence",
    "Tobacco industry deception": "media-influence",
    "Snowden disclosures": "government-influence",
    "Cambridge Analytica": "media-influence",
    "Epstein investigations": "government-influence",
    "Panama Papers": "government-influence", "Paradise Papers": "government-influence",
    "Israeli Aerospace Industries (IAI) founding": "israel-china",
    "Rostow family / Israel policy networks": "government-influence",
    "Promo": "government-influence",
}


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:70]


def main():
    init_case_records()
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS nexus_events(
          id INTEGER PRIMARY KEY, region TEXT, name TEXT, year INTEGER, angle TEXT,
          status TEXT, evidence_tier TEXT, wne_event_id TEXT, slug TEXT, source TEXT);
        CREATE TABLE IF NOT EXISTS nexus_nodes(
          id TEXT PRIMARY KEY, node_type TEXT, name TEXT, region TEXT,
          primary_event TEXT, role TEXT, source TEXT);
        CREATE TABLE IF NOT EXISTS nexus_edges(
          id TEXT PRIMARY KEY, from_node TEXT, to_node TEXT, from_name TEXT, to_name TEXT,
          theme TEXT, rel_type TEXT, description TEXT, source TEXT);
        CREATE TABLE IF NOT EXISTS nexus_claims(
          id TEXT PRIMARY KEY, source_name TEXT, subjects TEXT, proposition TEXT,
          evidence_label TEXT, source_url TEXT, origin TEXT);
        CREATE TABLE IF NOT EXISTS nexus_tracker(
          event_key TEXT PRIMARY KEY, event_id TEXT, region TEXT, name TEXT, year INTEGER,
          flags TEXT, source TEXT);
        """)

        # events
        ev_rows = XLSX["200+ Events"][1:]
        n = 0
        for r in ev_rows:
            name = (r.get("C") or "").strip()
            if not name:
                continue
            key = name
            wne = NAME_TO_WNE.get(key)
            if not wne:
                for k, v in NAME_TO_WNE.items():
                    if k.strip() and (k.strip().lower() in name.lower() or name.lower() in k.strip().lower()):
                        wne = v
                        break
            c.execute("""INSERT OR REPLACE INTO nexus_events
                         (id,region,name,year,angle,status,evidence_tier,wne_event_id,slug,source)
                         VALUES(?,?,?,?,?,?,?,?,?,'nexus-workbook')""",
                      (int(r.get("B") or 0), (r.get("A") or "").strip(), name,
                       int(r.get("D")) if str(r.get("D") or "").isdigit() else None,
                       (r.get("E") or "").strip(), (r.get("F") or "").strip(),
                       (r.get("G") or "").strip(), wne, slug(name)))
            n += 1

        # nodes
        for r in XLSX["People & Entities"][1:]:
            if not (r.get("A") or "").strip():
                continue
            c.execute("""INSERT OR REPLACE INTO nexus_nodes
                         (id,node_type,name,region,primary_event,role,source)
                         VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                      (r.get("A"), r.get("B"), r.get("C"), r.get("D"), r.get("E"), r.get("F")))

        # edges
        for r in XLSX["Nexus Relationships"][1:]:
            if not (r.get("A") or "").strip():
                continue
            c.execute("""INSERT OR REPLACE INTO nexus_edges
                         (id,from_node,to_node,from_name,to_name,theme,rel_type,description,source)
                         VALUES(?,?,?,?,?,?,?,?,'nexus-workbook')""",
                      (r.get("A"), r.get("B"), r.get("C"), r.get("D"), r.get("E"),
                       r.get("F"), r.get("G"), r.get("H")))

        # claims -> also into case_records so they search with everything else
        for r in XLSX["Source Claims"][1:]:
            if not (r.get("A") or "").strip():
                continue
            c.execute("""INSERT OR REPLACE INTO nexus_claims
                         (id,source_name,subjects,proposition,evidence_label,source_url,origin)
                         VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                      (r.get("A"), r.get("B"), r.get("C"), r.get("D"), r.get("E"), r.get("F")))
            row = c.execute("SELECT id FROM case_records WHERE name=? AND event_id=?",
                            ((r.get("C") or "")[:180], "government-influence")).fetchone()
            cid = row["id"] if row else __import__("uuid").uuid4().hex
            c.execute("""INSERT OR REPLACE INTO case_records
                         (id,event_id,name,years,y0,y1,actors,what_happened,israel_connection,
                          status,source,source_url,note,created_at)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (cid, "government-influence", (r.get("C") or "")[:180], "", None, None,
                       r.get("B"), (r.get("D") or "").strip(), "Israel linked",
                       (r.get("E") or "Attributed archive claim").strip()[:40],
                       r.get("B"), (r.get("F") or "").strip(), (r.get("E") or "").strip()[:900], now()))

        # tracker
        for r in XLSX["Research Tracker"][1:]:
            key = (r.get("C") or "").strip()
            if not key:
                continue
            flags = {c: (r.get(c) or "").strip() for c in "EFGHIJK"}
            c.execute("""INSERT OR REPLACE INTO nexus_tracker
                         (event_key,event_id,region,name,year,flags,source)
                         VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                      (key, r.get("A"), r.get("B"), key,
                       int(r.get("D")) if str(r.get("D") or "").isdigit() else None,
                       json.dumps(flags, ensure_ascii=False)))

        counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("nexus_events", "nexus_nodes", "nexus_edges", "nexus_claims",
                            "nexus_tracker", "case_records")}
        linked = c.execute("""SELECT COUNT(*) FROM nexus_events WHERE wne_event_id IS NOT NULL""").fetchone()[0]
        regions = [r[0] for r in c.execute("SELECT DISTINCT region FROM nexus_events ORDER BY region")]
        span = c.execute("SELECT MIN(year), MAX(year) FROM nexus_events").fetchone()

    print("imported:")
    for k, v in counts.items():
        print(f"  {k:16s} {v}")
    print(f"  events mapped to a WNE event id: {linked}")
    print(f"  regions: {regions}")
    print(f"  year span: {span[0]} - {span[1]}")


if __name__ == "__main__":
    main()
