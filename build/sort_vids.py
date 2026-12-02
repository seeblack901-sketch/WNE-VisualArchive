#!/usr/bin/env python3
"""
Route the 18 unsorted clips in N:\\vis into the correct WNE event albums.

Evidence basis (see routing_ledger.json for per-item detail):
  - filename text (channel + description)
  - ffprobe: duration, resolution, codec
  - extracted keyframe at t=15s, visually inspected
  - broadcast watermarks / date stamps read off the frames
    (Channel 4, C-SPAN "Yesterday" 11-02-09, CBS News, RT, DW, TikTok, BTN)

Rules honoured:
  - originals are MOVED, never modified
  - period footage and modern commentary are separated by subcategory name
  - every row records provenance, rights, and an audit note
  - re-runnable: skips files already at their destination
"""
import os, json, csv, shutil, hashlib, subprocess, io, sys
from datetime import datetime, timezone

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

VIS = r"N:\vis"
SORT_DIR = os.path.join(VIS, "SORT THESE VIDS TO APPROPRIATE PLACES")
LEDGER = os.path.join(VIS, "ROUTING_LEDGER.json")
MANIFEST = os.path.join(VIS, "ASSET_MANIFEST.csv")
FRAMES = r"C:\Users\skylerdt\Documents\Default Project\vid_frames"

# ---------------------------------------------------------------- routing table
# album            subcategory                     wne_event                    rights
ROUTES = [
 # 01 Channel 4 documentary: "The Plot to Kill 6 Million Germans" (Nakam, 1945)
 dict(album="07_ISRAEL_1948", sub="01_Holocaust_Context", event="israel-1948",
      rights="permission", rights_note="Broadcast documentary (Channel 4, 2 Nov 2009 'The Plot to Kill 6 Million Germans'); permission/licence required for reuse",
      topic="Nakam underground 1945-46; Channel 4 documentary on post-Holocaust organisation",
      provenance="broadcast_documentary", confidence="high",
      rationale="Frame shows Channel 4 logo + 'The Plot to Kill 6 Million Germans' title card and 11-02-09 date stamp; subject is the 1945 Nakam group named in the filename."),
 # 02 C-SPAN rebroadcast 11 Feb 2009: Mario Cuomo, 1989 NYC mayoral election
 dict(album="03_RFK_1968", sub="09_NYC_Mayoral_Legacy", event="rfk",
      rights="public-domain", rights_note="C-SPAN rebroadcast of public-access proceedings (11-02-09); US federal broadcast, verify before publication",
      topic="1989 New York City mayoral election; New York Democratic politics",
      provenance="archival_broadcast", confidence="medium",
      rationale="C-SPAN 'Yesterday' watermark and 11-02-09 date stamp; speaker identified as Mario Cuomo (yarmulke visible). NYC mayoral lineage sits with the RFK 1968 NYC-mayoral material in this archive."),
 # 03 Trump/Schumer Oval Office clip
 dict(album="08_GOVERNMENT_INFLUENCE", sub="01_Congressional_Pressures", event="government-influence",
      rights="unknown", rights_note="News clip (cable broadcast); rights not cleared, no reuse without licence",
      topic="Democratic senators and Israel policy; Schumer-Trump meeting",
      provenance="broadcast_news", confidence="high",
      rationale="Frame shows Trump in the Oval Office with 'TEXT POTUS TO 45470' chyron and subtitle 'I think Schumer probably gets it because he's been around a long time'."),
 # 04 Hakeem Jeffries clip
 dict(album="08_GOVERNMENT_INFLUENCE", sub="01_Congressional_Pressures", event="government-influence",
      rights="unknown", rights_note="News clip (CBS News watermark); rights not cleared",
      topic="Hakeem Jeffries and Democratic Party provisions",
      provenance="broadcast_news", confidence="high",
      rationale="Frame shows Hakeem Jeffries at a podium with the US House flag and a CBS News watermark."),
 # 05 Dutch 1940s station footage
 dict(album="07_ISRAEL_1948", sub="01_Holocaust_Context", event="israel-1948",
      rights="unknown", rights_note="Period archival footage, provenance unestablished; do not publish until source (e.g. Dutch national archive) is confirmed",
      topic="Post-war evacuation of Jewish survivors by train, Netherlands",
      provenance="period_archival_unverified", confidence="medium",
      rationale="Frame shows 1940s period colour footage of a crowd boarding a train with an aid banner; filename states Jews were escorted on trains. Period footage, origin unverified."),
 # 06 Israeli media wall
 dict(album="07_ISRAEL_1948", sub="03_Hasbara_Influence", event="israel-1948",
      rights="unknown", rights_note="Contemporary press footage; rights not cleared",
      topic="Israeli hasbara (state communication) tactics",
      provenance="broadcast_news", confidence="high",
      rationale="Frame shows a speaker at an Israeli press backdrop carrying i24News / Times of Israel / Arutot logos."),
 # 07 C-SPAN CIA drug-trafficking hearing
 dict(album="04_COINTELPRO", sub="10_CIA_Covert_Ops", event="government-influence",
      rights="public-domain", rights_note="C-SPAN coverage of a US congressional hearing; public access, verify before publication",
      topic="Allegations of CIA involvement in drug trafficking; John Deutch hearing",
      provenance="archival_broadcast", confidence="high",
      rationale="Frame carries the C-SPAN caption 'ALLEGATIONS OF CIA INVOLVEMENT IN DRUG TRAFFICKING' over a 1994 hearing room.",
      event_note="No exact WNE event exists for CIA drug-traffic allegations; nearest listed event is government-influence. Flagged for review."),
 # 08 Rothschild / Balfour interview
 dict(album="07_ISRAEL_1948", sub="02_Balfour_Rothschild", event="israel-1948",
      rights="unknown", rights_note="Documentary interview; rights not cleared",
      topic="Balfour Declaration and the Rothschild role in Palestine",
      provenance="documentary_interview", confidence="high",
      rationale="Frame shows a seated interview pair; filename states 'Britain promised Palestine to the Rothschilds'."),
 # 09 Iran broadcast
 dict(album="10_IRAN_FOREIGN_POLICY", sub="01_Iran_Broadcasts", event="israel-russia-sanctions",
      rights="unknown", rights_note="Reposted broadcast; rights not cleared",
      topic="Iran address to the American people",
      provenance="broadcast_news", confidence="high",
      rationale="Frame shows a televised address with Arabic subtitles."),
 # 10 Rubio Federalist Society clip
 dict(album="10_IRAN_FOREIGN_POLICY", sub="02_Foreign_Policy_Clips", event="israel-russia-sanctions",
      rights="unknown", rights_note="RT republication of a 2016 speech; rights not cleared",
      topic="Marco Rubio on North Korea and Iran",
      provenance="broadcast_speech", confidence="high",
      rationale="Frame shows Marco Rubio at the 2016 Federalist Society National Convention with an RT Live watermark."),
 # 11 Chris Kyle
 dict(album="11_AMERICANS_KILLED", sub="01_Foreign_Combat", event="americans-killed",
      rights="unknown", rights_note="Social-media repost; rights not cleared",
      topic="Chris Kyle, US sniper in Iraq; Americans harmed in foreign conflicts",
      provenance="social_media_repost", confidence="high",
      rationale="Frame shows Chris Kyle in two photographs; Arabic filename names him and describes a rooftop grenade throw in a US city."),
 # 12 Schumer meme
 dict(album="09_MEDIA_INFLUENCE", sub="01_Meme_Narrative", event="media-influence",
      rights="unknown", rights_note="Social-media repost with burned-in captions; rights not cleared",
      topic="Meme framing of Chuck Schumer and the Democratic Senate leadership",
      provenance="social_media_repost", confidence="high",
      rationale="Frame is archival Schumer footage with burned-in caption 'U.S. Chuck Schumer in 80's talking about being boo's by the Democrat convention' and a TikTok watermark."),
 # 13 Stephen Miller 2003
 dict(album="08_GOVERNMENT_INFLUENCE", sub="02_Policy_Atrocity", event="government-influence",
      rights="unknown", rights_note="News footage (Breakthrough News, 2003); rights not cleared",
      topic="Stephen Miller, 2003 Yale disruption, torture and policy",
      provenance="broadcast_news", confidence="high",
      rationale="Frame carries the '2003 BREAKTHROUGH NEWS' bug and shows Stephen Miller in a vehicle."),
 # 14 Illuminati 1489
 dict(album="09_MEDIA_INFLUENCE", sub="02_Secret_Societies_Narrative", event="media-influence",
      rights="unknown", rights_note="Social-media repost with archival still; rights not cleared",
      topic="Narrative of the 1489 secret letter and the Illuminati",
      provenance="social_media_repost", confidence="high",
      rationale="Frame is a historical painting captioned 'Nassi (le Grand Sanhedrin)' with burned-in 'ANY MERCY WHATEVER' text."),
 # 15 USS Liberty - CDR Dave Lewis
 dict(album="12_USS_LIBERTY", sub="01_Veterans_Association", event="uss-liberty",
      rights="permission", rights_note="USS Liberty Veterans Association recording; permission required from the association",
      topic="USS Liberty intelligence detachment testimony",
      provenance="interview_record", confidence="high",
      rationale="Frame shows a veteran interview with a 'USS Liberty Veterans Assn.' watermark; filename names CDR Dave Lewis, Head of the Intelligence Detachment."),
 # 16 USS Liberty - Medal of Honor
 dict(album="12_USS_LIBERTY", sub="01_Veterans_Association", event="uss-liberty",
      rights="permission", rights_note="USS Liberty Veterans Association recording; permission required from the association",
      topic="USS Liberty Medal of Honor recipients",
      provenance="interview_record", confidence="high",
      rationale="Frame shows Col. Mitchell Paige, Congressional Medal of Honor, with a USS Liberty Veterans Association watermark."),
 # 17 Netanyahu / Balfour
 dict(album="07_ISRAEL_1948", sub="02_Balfour_Rothschild", event="israel-1948",
      rights="unknown", rights_note="DW broadcast interview; rights not cleared",
      topic="Netanyahu on the end of the Balfour Declaration",
      provenance="broadcast_interview", confidence="high",
      rationale="Frame shows Benjamin Netanyahu with a DW watermark; filename states he is 'basically confirming the ending to the Balfour story'."),
 # 18 antisemitism response
 dict(album="07_ISRAEL_1948", sub="03_Hasbara_Influence", event="israel-1948",
      rights="unknown", rights_note="Social-media repost; rights not cleared",
      topic="Response to antisemitism; modern advocacy framing",
      provenance="social_media_repost", confidence="high",
      rationale="Frame shows a bearded man in a headscarf with burned-in 'ANY MERCY WHATEVER' caption; filename references the question 'Why do you hate jews'."),
]

assert len(ROUTES) == 18, f"expected 18 routes, got {len(ROUTES)}"

# ---------------------------------------------------------------- helpers
def sha256(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def probe(path):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    try:
        r = subprocess.run([ffprobe, "-v", "quiet", "-print_format", "json",
                            "-show_format", "-show_streams", path],
                           capture_output=True, timeout=90)
        d = json.loads(r.stdout.decode("utf-8", "replace"))
        v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
        return {"duration_s": round(float(d.get("format", {}).get("duration", 0) or 0), 1),
                "width": v.get("width"), "height": v.get("height"),
                "codec": v.get("codec_name"), "bitrate": d.get("format", {}).get("bit_rate")}
    except Exception:
        return {}

# ---------------------------------------------------------------- order files
# Original inventory is fixed (captured before any move) so a partial run can resume.
ORIGINAL = json.load(open(os.path.join(FRAMES, "meta.json"), encoding="utf-8"))
files = [m["file"] for m in ORIGINAL]
assert len(files) == 18, f"expected 18 files, got {len(files)}"
present = [f for f in files if os.path.exists(os.path.join(SORT_DIR, f))]
print(f"inventory: {len(files)} | still in sort dir: {len(present)} | already routed: {len(files)-len(present)}")

ledger = {"schema": "wne.routing-ledger.v1",
          "generated_at": datetime.now(timezone.utc).isoformat(),
          "source_dir": SORT_DIR,
          "evidence_methods": ["filename text", "ffprobe metadata", "extracted keyframe at t=15s (visual inspection)",
                               "broadcast watermark / date stamp read from frames"],
          "moves": []}

manifest_new_rows = []
for fn, route in zip(files, ROUTES):
    src = os.path.join(SORT_DIR, fn)
    dest_dir = os.path.join(VIS, route["album"], route["sub"])
    dest = os.path.join(dest_dir, fn)
    os.makedirs(dest_dir, exist_ok=True)
    already = not os.path.exists(src) and os.path.exists(dest)
    if os.path.exists(src):
        if os.path.exists(dest):
            raise SystemExit(f"destination already exists: {dest}")
        shutil.move(src, dest)
    meta = probe(dest)
    entry = {
        "source_file": fn,
        "destination": os.path.relpath(dest, VIS).replace("\\", "/"),
        "album": route["album"], "subcategory": route["sub"],
        "wne_event_id": route["event"], "wne_event_note": route.get("event_note", ""),
        "rights": route["rights"], "rights_note": route["rights_note"],
        "authenticity_lane": "unverified",
        "provenance_type": route["provenance"],
        "wne_topic": route["topic"],
        "confidence": route["confidence"],
        "rationale": route["rationale"],
        "sha256": sha256(dest),
        "bytes": os.path.getsize(dest),
        "evidence": meta,
        "already_routed": already,
    }
    ledger["moves"].append(entry)
    manifest_new_rows.append({
        "album": route["album"], "subcategory": route["sub"], "filename": entry["destination"],
        "title": fn[:-4] if fn.lower().endswith(".mp4") else fn,
        "date": "", "people": "", "location": "",
        "source": "User-supplied clip (routed from SORT THESE VIDS)",
        "source_url": "", "download_url": "",
        "width": meta.get("width", ""), "height": meta.get("height", ""),
        "bytes": entry["bytes"], "mime": "video/mp4", "license": "",
        "rights_note": route["rights_note"], "wne_topic": route["topic"],
    })
    print(f"routed  {fn[:58]:60s} -> {entry['destination'][:52]}")

# ---------------------------------------------------------------- ledger + manifest
json.dump(ledger, open(LEDGER, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

existing = []
if os.path.exists(MANIFEST):
    with open(MANIFEST, encoding="utf-8", errors="replace", newline="") as f:
        rdr = csv.DictReader(f)
        cols = [c.lstrip("\ufeff") for c in (rdr.fieldnames or [])]
        for r in rdr:
            r["\ufeffalbum"] = r.get("\ufeffalbum", "")
            existing.append(r)
    if existing:
        cols = list(existing[0].keys())

with open(MANIFEST, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in existing:
        w.writerow({c: r.get(c, "") for c in cols})
    for r in manifest_new_rows:
        w.writerow({c: r.get(c, "") for c in cols})

print()
print("ledger :", LEDGER)
print("manifest rows added:", len(manifest_new_rows), "| total now:", len(existing) + len(manifest_new_rows))
print("remaining in sort dir:", len([f for f in os.listdir(SORT_DIR) if os.path.isfile(os.path.join(SORT_DIR, f))]))
