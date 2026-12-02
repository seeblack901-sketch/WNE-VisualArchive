import json, sqlite3, urllib.request

ROOT = r"M:\WNE\Visual_Archive"
DB = ROOT + r"\data\archive.sqlite3"

# --- JFK event metadata + 6 collections (from investigation_atlas.json)
atlas = json.load(open(ROOT + r"\investigation_atlas.json", encoding="utf-8"))
jfk = next(g for g in atlas["groups"] for e in g["items"] if e["id"] == "jfk") if False else None
# find jfk in events
events = [e for e in atlas.get("events", []) if e["id"] == "jfk"]
jfk_event = events[0] if events else {"id": "jfk", "name": "JFK Assassination", "year": 1963, "category": "Assassination"}
colls = [c for c in atlas.get("collections", [])] if "collections" in atlas else []
# collections live in collection_config; reconstruct from app-style groups
groups = [
    {"id": "1963-11-22", "name": "November 22, 1963 — Motorcade & Dealey Plaza", "scope": "Motorcade route, Elm Street, Dealey Plaza, Texas School Book Depository, Triple Underpass, bystanders, Zapruder/Nix/Muchmore films"},
    {"id": "dealey-then-now", "name": "Dealey Plaza — Then and Now", "scope": "Historic and modern views of Dealey Plaza, Elm Street, the depository, and the Triple Underpass"},
    {"id": "warren", "name": "Warren Commission", "scope": "Commission exhibits, testimony, FBI/Secret Service reports, ballistics, autopsy, exhibits CE-1 to CE-258"},
    {"id": "fbi-secret-service", "name": "FBI / Secret Service", "scope": "FBI investigation, Secret Service protection, internal reports, later releases"},
    {"id": "church-hsca", "name": "Church Committee / HSCA", "scope": "Congressional investigations, acoustic evidence, organized-crime and intelligence angles"},
    {"id": "journalists-artists", "name": "Press, Photographers, Film", "scope": "Eyewitness films, press photography, oral histories, newsreels"},
]

# --- specialist sources (from event_sources.json)
es = json.load(open(ROOT + r"\event_sources.json", encoding="utf-8"))
jfk_sources = es.get("events", {}).get("jfk", [])

# --- link registry health
lr = json.load(open(ROOT + r"\link_registry.json", encoding="utf-8"))
reg_sources = lr.get("sources", {})

# --- text corpus stats
conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
text_stats = {
    "articles": conn.execute("SELECT COUNT(*) FROM articles WHERE event_id='jfk'").fetchone()[0],
    "quotes": conn.execute("SELECT COUNT(*) FROM quotes WHERE event_id='jfk'").fetchone()[0],
    "claims": conn.execute("SELECT COUNT(*) FROM claims WHERE event_id='jfk'").fetchone()[0],
}
sample_articles = [dict(r) for r in conn.execute(
    "SELECT id,title,publication,source_url,rights_status FROM articles WHERE event_id='jfk' ORDER BY rowid LIMIT 8").fetchall()]
sample_quotes = [dict(r) for r in conn.execute(
    "SELECT id,speaker,substr(text,1,140) text FROM quotes WHERE event_id='jfk' ORDER BY rowid LIMIT 8").fetchall()]
conn.close()

# --- Wayback snapshot count for a retired JFK page
import urllib.request
try:
    w = json.loads(urllib.request.urlopen(
        "https://web.archive.org/cdx/search/cdx?url=https://www.jfk.org/collection-landing/&output=json&limit=5&filter=statuscode:200&sort=reverse",
        timeout=20).read())
    wayback_count = len(w) - 1 if isinstance(w, list) and len(w) > 1 else 0
except Exception:
    wayback_count = 0

# --- pointer pack document
pack = {
    "schema": "wne.jfk-pointer-pack.v1",
    "purpose": "Every JFK evidence destination as a verified pointer. Links only — no originals downloaded, no claims made beyond what the source publishes. Each entry carries health (live / bot_blocked) so the map can degrade gracefully.",
    "event": {
        "id": "jfk", "name": "JFK Assassination", "year": 1963, "category": "Assassination",
        "note": "Six research collections. Source targets are research leads, not verified holdings.",
    },
    "collections": groups,
    "specialist_sources": [
        {"id": sid, "name": reg_sources.get(sid, {}).get("name", sid),
         "url": reg_sources.get(sid, {}).get("url"), "focus": reg_sources.get(sid, {}).get("focus", ""),
         "health": reg_sources.get(sid, {}).get("health", "unknown"),
         "search_url": reg_sources.get(sid, {}).get("search_url")}
        for sid in jfk_sources],
    "text_corpus": {
        "counts": text_stats,
        "sample_articles": sample_articles,
        "sample_quotes": sample_quotes,
        "endpoints": {"search": "/api/text/search", "phrase_timeline": "/api/phrase-timeline", "ingest": "/api/text/ingest", "claims": "/api/text/claims"},
    },
    "wayback": {"retired_jfk_page": "https://www.jfk.org/collection-landing/", "snapshots_available": wayback_count,
                "recovery_endpoint": "/api/wayback/recover?url="},
    "spatial": {
        "status": "metadata only — no surveyed data ingested",
        "landmarks": [
            {"name": "Dealey Plaza", "lat": 32.7787, "lon": -96.8084, "precision": "approximate", "note": "Contextual anchor only; not a forensic coordinate."},
            {"name": "Texas School Book Depository (Sixth Floor Museum)", "lat": 32.7789, "lon": -96.8086, "precision": "approximate"},
            {"name": "Triple Underpass", "lat": 32.7780, "lon": -96.8092, "precision": "approximate"},
            {"name": "Grassy Knoll", "lat": 32.7790, "lon": -96.8080, "precision": "approximate, contested"},
        ],
        "providers": ["usgs", "dallasgis", "opentopo", "osm", "loc", "habs", "nara", "nli"],
        "endpoints": {"layers": "/api/spatial/layers/{event_id}", "export": "/api/spatial/export/{event_id}", "camera_pairs": "/api/spatial/camera-pairs/{event_id}"},
    },
    "rights": {
        "rule": "Originals never auto-downloaded. Discovery leads require explicit approval. Rights, provenance, authenticity are separate fields.",
        "rights_ladder": ["unknown", "public-domain", "cc-by", "cc-by-sa", "permission", "restricted"],
        "authenticity_lanes": ["unverified", "archive", "recreation"],
    },
    "endpoints": {
        "health": "/health", "dossier": "/api/dossiers/jfk", "atlas": "/api/atlas", "search": "/api/search",
        "discover": "/api/discover", "text_search": "/api/text/search", "phrase_timeline": "/api/phrase-timeline",
        "wayback": "/api/wayback/recover", "qc": "/api/qc/assess", "sources": "/api/events/jfk/sources",
        "research_plan": "/api/events/jfk/research-plan", "link_registry": "/api/link-registry",
        "provider_health": "/api/providers/health",
    },
    "note": "Pointer pack only. No archival footage, 3D scans, LiDAR, drone imagery, or GIS layers are ingested. Those remain institutional links awaiting explicit approval and ingest.",
}

out = ROOT + r"\JFK-POINTER-PACK\jfk-adversarial-packet.json"
json.dump(pack, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("wrote", out)
print("sources:", len(pack["specialist_sources"]))
print("text:", pack["text_corpus"]["counts"])
print("wayback snapshots:", pack["wayback"]["snapshots_available"])
print("landmarks:", len(pack["spatial"]["landmarks"]))
