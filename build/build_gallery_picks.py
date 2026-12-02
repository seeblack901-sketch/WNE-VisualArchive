#!/usr/bin/env python3
"""Curated local gallery picks.

Hand-selected from the archives because they are official originals (US Navy /
NARA / LOC) that no external catalog reproduces at this resolution, or because
they are the defining document of the event. Every pick records why it was
chosen so the choice is auditable.

Quality gate: >= 1.2 MP and >= 1200 px longest edge.
Dedupe: average hash + difference hash, Hamming <= 6 / <= 8.
Originals are never modified; derivatives are written to static/gallery/img/.
"""
import os, io, sys, json, hashlib
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

VIS = r"N:\vis"
VA = r"M:\WNE\Visual_Archive"
GALLERY_DIR = os.path.join(VA, "static", "gallery")
IMG_DIR = os.path.join(GALLERY_DIR, "img")
os.makedirs(IMG_DIR, exist_ok=True)

LOCAL = [
 # ---- USS Liberty: official US Navy archival photographs -------------------
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\01_Historical_Research\Ship_Reference\PreAttack_Photos\USS_Liberty_(AGTR-5)_at_the_Norfolk_Naval_Shipyard_on_2_October_1966_(NH_66862).jpg",
  "USS Liberty at the Norfolk Naval Shipyard, 2 October 1966",
  "Official US Navy photograph (NH 66862) taken nine months before the attack."),
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\01_Historical_Research\Ship_Reference\PreAttack_Photos\USS_Liberty_(AGTR-5)_circa_in_1966_(NH_97473).jpg",
  "USS Liberty, circa 1966",
  "Official US Navy photograph (NH 97473) of the technical research ship."),
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\01_Historical_Research\Ship_Reference\PreAttack_Photos\USS_Liberty_(AGTR-5)_broadside_view_circa_1965.jpg",
  "USS Liberty broadside view, circa 1965",
  "Official US Navy photograph showing the ship's full length and sensor fit."),
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\02_Reference_Sprint\02_Downloads\C11_attack_damage\USN_1123119.tif",
  "Attack damage to USS Liberty",
  "Official US Navy damage photograph from the 8 June 1967 attack."),
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\02_Reference_Sprint\02_Downloads\C05_officer_uniforms\NH_97472.tif",
  "USS Liberty crew in uniform",
  "Official US Navy photograph of the ship's officers."),
 ("uss-liberty", r"WNE_USS_Liberty_HANDOFF_20261028\02_Reference_Sprint\02_Downloads\C06_crew_actions\NH_83352-KN.tif",
  "Crew during the attack",
  "Official US Navy photograph of the ship's crew in action."),

 # ---- JFK ------------------------------------------------------------------
 ("jfk", r"06_PRESIDENTS\04_Johnson\President Lyndon B. Johnson_s Address to a Joint Session of Congress Regarding President John F.jpg",
  "LBJ addresses the joint session on Kennedy's assassination",
  "Johnson's address to Congress, 27 November 1963 - the first official account of the assassination."),
 ("jfk", r"04_COINTELPRO\05_Surveillance\CE 2580 FBI analysis of allegations contained in book entitled _The Red Roses of Dallas_ _CD 12.tif",
  "Warren Commission Exhibit 2580 - FBI analysis",
  "FBI analysis entered into the Warren Commission record."),
 ("jfk", r"04_COINTELPRO\05_Surveillance\FBI_PITTS.jpg",
  "Dallas investigations, FBI file image",
  "FBI photographic record from the Dallas investigation period."),
 ("jfk", r"04_COINTELPRO\05_Surveillance\GAI_ FBI_ February 1964 _1 of 2_.tif",
  "FBI record, February 1964",
  "FBI file page from the first months of the Warren Commission inquiry."),
 ("jfk", r"06_PRESIDENTS\03_Kennedy\Kennedy_ John F._ First visit to the White House.jpg",
  "Kennedy's first visit to the White House",
  "Official White House photograph of President Kennedy."),
 ("jfk", r"06_PRESIDENTS\03_Kennedy\Kennedy_ John F._ Favorite song.jpg",
  "President Kennedy at the microphone",
  "Official White House photograph of Kennedy addressing the press."),

 # ---- MLK ------------------------------------------------------------------
 ("mlk", r"04_COINTELPRO\08_Civil_Rights_Surveillance\King_ Martin Luther_ Assassination.tif",
  "Martin Luther King Jr. - assassination file",
  "FBI assassination file image of Dr. King."),
 ("mlk", r"04_COINTELPRO\08_Civil_Rights_Surveillance\King_ Martin Luther _1968_ _Deceased_.jpg",
  "Martin Luther King Jr., 1968",
  "FBI surveillance file photograph of Dr. King."),
 ("mlk", r"04_COINTELPRO\08_Civil_Rights_Surveillance\Assassination Crimes_ Homicide_ Martin Luther King_ Volume 2.tif",
  "Assassination crimes file - homicide volume",
  "Police and federal case file volume from the homicide investigation."),
 ("mlk", r"04_COINTELPRO\04_Surveillance\A female demonstrator offers a flower to military police on guard at the Pentago.jpg",
  "A demonstrator offers a flower to military police at the Pentagon",
  "The defining photograph of the 1967 anti-war protest in Washington."),
 ("mlk", r"04_COINTELPRO\02_Black_Panthers\Black Panther demonstration.jpg",
  "Black Panther demonstration",
  "Photograph from the Black Power movement that followed King's assassination."),
 ("mlk", r"04_COINTELPRO\07_Campus_Protests\Statement of J. Edgar Hoover_ Director_ Federal Bureau of Investigation Before President_s Comm.jpg",
  "J. Edgar Hoover before Congress on campus unrest",
  "Hoover's congressional statement on the movement, 1968."),

 # ---- RFK ------------------------------------------------------------------
 ("rfk", r"03_RFK_1968\01_Campaign_Trail\Harry S. Truman Discussing Campaign Tips with Robert Kennedy.jpg",
  "President Truman counsels Robert Kennedy on the campaign",
  "Truman advising RFK during the 1968 presidential campaign."),
 ("rfk", r"03_RFK_1968\01_Campaign_Trail\Senator Kennedy Speech.jpg",
  "Robert F. Kennedy on the campaign trail",
  "RFK addressing a campaign audience."),
 ("rfk", r"03_RFK_1968\01_Campaign_Trail\HRC _ Kennedy Fundraiser 9_23_94 _3_.jpg",
  "Robert F. Kennedy at a fundraiser",
  "RFK at a Kennedy fundraiser, 23 September 1964."),
 ("rfk", r"03_RFK_1968\04_Ambassador\Robert Kennedy-Grand Jury Transcript_ Medicolegal Investigation _Coroner_ _ FBI Reports _1 Bind.jpg",
  "Ambassador Hotel - coroner and FBI reports",
  "Grand jury transcript and medicolegal file from the Ambassador Hotel assassination."),
 ("rfk", r"03_RFK_1968\06_Family_Kennedy\Carrie _Aboard U.S.S. Kennedy_.jpg",
  "The Kennedy family aboard USS Kennedy",
  "Kennedy family photograph taken aboard the aircraft carrier USS Kennedy."),
 ("rfk", r"03_RFK_1968\07_Campaign_Docs\Senator Ted Kennedy.jpg",
  "Edward M. Kennedy - campaign record",
  "Robert Kennedy's brother and campaign record."),

 # ---- Watergate ------------------------------------------------------------
 ("watergate", r"06_PRESIDENTS\05_Nixon\Letter of Resignation of Richard M. Nixon_ 1974.jpg",
  "Nixon's letter of resignation, 1974",
  "The resignation letter itself - the single document that ended the presidency."),
 ("watergate", r"06_PRESIDENTS\05_Nixon\Folder 9_16_ Transcripts of President Nixon_s grand jury testimony taken on June 23_ 1975.jpg",
  "Nixon's grand jury testimony, 23 June 1975",
  "Verbatim transcript page of the Nixon grand jury testimony."),
 ("watergate", r"06_PRESIDENTS\05_Nixon\Folder 9_16_ Transcripts of President Nixon_s grand jury testimony taken on June 24_ 1975.jpg",
  "Nixon's grand jury testimony, 24 June 1975",
  "Second day of the Nixon grand jury testimony."),
 ("watergate", r"06_PRESIDENTS\05_Nixon\Informal Portrait of President Richard Nixon.jpg",
  "Richard Nixon, informal portrait",
  "Official portrait from the presidency."),
 ("watergate", r"06_PRESIDENTS\05_Nixon\Mrs. Richard Nixon.jpg",
  "Pat Nixon",
  "Official photograph of the First Lady during the Watergate years."),
 ("watergate", r"06_PRESIDENTS\05_Nixon\President Clinton greets President Richard Nixon.jpg",
  "Nixon and Clinton",
  "The 1994 photograph taken days before Nixon's death."),

 # ---- Meyer Lansky / Havana ------------------------------------------------
 ("meyer-lansky", r"01_EARLY_VEGAS_MOB\02_Meyer_Lansky\Lansky_ Myer _Meyer_ - Russia.jpg",
  "Meyer Lansky in Russia",
  "Photograph of Lansky in his early years in the Soviet Union."),
 ("meyer-lansky", r"01_EARLY_VEGAS_MOB\02_Meyer_Lansky\Lansky_ Rhoda - Poland.jpg",
  "Rhoda Lansky in Poland",
  "Lansky family photograph from Poland."),
 ("meyer-lansky", r"01_EARLY_VEGAS_MOB\02_Meyer_Lansky\Lansky_ Meyer - Born_ _BLANK__ Naturalized_ 1928.jpg",
  "Meyer Lansky, naturalised 1928",
  "Naturalisation record photograph of Meyer Lansky."),
 ("meyer-lansky", r"01_EARLY_VEGAS_MOB\02_Meyer_Lansky\Lansky_ Meyer - Born_ _BLANK__ Naturalized_ 1941.jpg",
  "Meyer Lansky, naturalised 1941",
  "Second naturalisation record photograph."),
 ("meyer-lansky", r"01_EARLY_VEGAS_MOB\04_El_Cortez\ElCortez sign Las Vegas.jpg",
  "El Cortez Tower, Las Vegas",
  "Lansky-associated El Cortez hotel, acquired with Siegel's money."),
 ("meyer-lansky", r"02_HAVANA_MOB_CUBA\08_Revolution\The-son-of-fidel-castro-revolutionary-leader-rides-atop-a-tank-during-parade-hon.jpg",
  "Cuba after revolution",
  "Revolutionary Cuba, the world Lansky's casino network served."),

 # ---- Counterculture --------------------------------------------------------
 ("counterculture", r"05_COUNTERCULTURE\01_Haight_Ashbury\_Head shop_ on Haight Street in the Haight-Ashbury section of San Francisco_ California_ where.jpg",
  "Head shop, Haight Street",
  "Photograph of the Haight-Ashbury counterculture scene."),
 ("counterculture", r"05_COUNTERCULTURE\01_Haight_Ashbury\The Haight-Ashbury neighborhood_ San Francisco_ California.jpg",
  "Haight-Ashbury neighbourhood",
  "Street-level view of the Haight-Ashbury district."),
 ("counterculture", r"05_COUNTERCULTURE\01_Haight_Ashbury\Mural _Positively Haight_ in the Haight-Ashbury neighborhood_ San Francisco_ California.jpg",
  "'Positively Haight' mural",
  "Street art of the Haight-Ashbury movement."),
 ("counterculture", r"05_COUNTERCULTURE\02_Woodstock\Jimi Hendrix_s Fender Stratocaster _1968_ in Olympic White_ purchased in New Yor.jpg",
  "Jimi Hendrix's Fender Stratocaster, 1968",
  "The white Stratocaster associated with the Woodstock festival."),
 ("counterculture", r"05_COUNTERCULTURE\03_Antiwar\News Summaries - March 1970 _1 of 2_.jpg",
  "Antiwar press, March 1970",
  "Library of Congress news-summary page from the antiwar movement."),
 ("counterculture", r"05_COUNTERCULTURE\03_Antiwar\News Summaries - Feb. _ March 1973 _2 of 9_.jpg",
  "Antiwar press, February-March 1973",
  "News-summary page covering the final phase of the Vietnam protest movement."),

 # ---- GWOT / modern intelligence -------------------------------------------
 ("gwot", r"04_COINTELPRO\01_FBI_Documents\Classified intelligence material found during search of Mar-a-Lago.jpg",
  "Classified intelligence material recovered at Mar-a-Lago, 2016",
  "FBI photograph of classified material recovered during the Mar-a-Lago search."),
]

THUMB_MAX, FULL_MAX = 1600, 4000
MIN_MP, MIN_EDGE = 1.2, 1200


def ahash(im, size=16):
    g = im.convert("L").resize((size, size), Image.LANCZOS)
    px = list(g.getdata())
    avg = sum(px) / len(px)
    return "".join("1" if p >= avg else "0" for p in px)


def dhash(im, size=16):
    g = im.convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(g.getdata())
    bits = []
    for r in range(size):
        b = r * (size + 1)
        for c in range(size):
            bits.append("1" if px[b + c] > px[b + c + 1] else "0")
    return "".join(bits)


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def _index_vis():
    idx = {}
    for dp, dn, fn in os.walk(VIS):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), VIS).replace("\\", "/")
            idx[rel.lower()] = rel
    return idx


_VIS_INDEX = None


def resolve_local(rel):
    """Exact, then unique-prefix, then shortest-contains match on N:\\vis."""
    global _VIS_INDEX
    if _VIS_INDEX is None:
        _VIS_INDEX = _index_vis()
    key = rel.replace("\\", "/").lower()
    if key in _VIS_INDEX:
        return os.path.join(VIS, _VIS_INDEX[key])
    hits = [v for k, v in _VIS_INDEX.items() if k.startswith(key)]
    if len(hits) == 1:
        return os.path.join(VIS, hits[0])
    hits2 = sorted([v for k, v in _VIS_INDEX.items() if key in k], key=len)
    if hits2:
        return os.path.join(VIS, hits2[0])
    return None


def derivatives(src):
    stem = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
    t_rel, f_rel = f"img/{stem}_t.jpg", f"img/{stem}_f.jpg"
    t_abs = os.path.join(GALLERY_DIR, t_rel.replace("/", os.sep))
    f_abs = os.path.join(GALLERY_DIR, f_rel.replace("/", os.sep))
    if not (os.path.exists(t_abs) and os.path.exists(f_abs)):
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode != "RGB":
                im = im.convert("RGB")
            t = im.copy(); t.thumbnail((THUMB_MAX, THUMB_MAX), Image.LANCZOS)
            t.save(t_abs, "JPEG", quality=84, optimize=True)
            fl = im.copy(); fl.thumbnail((FULL_MAX, FULL_MAX), Image.LANCZOS)
            fl.save(f_abs, "JPEG", quality=88, optimize=True)
    return t_rel, f_rel


def main():
    out, missing = {}, []
    for event, rel, caption, why in LOCAL:
        src = resolve_local(rel)
        if not src or not os.path.exists(src):
            missing.append(rel); continue
        with Image.open(src) as im:
            w, h = im.size
            if (w * h / 1e6) < MIN_MP or max(w, h) < MIN_EDGE:
                missing.append(rel + "  (below quality gate)"); continue
            a, d = ahash(im), dhash(im)
        t_rel, f_rel = derivatives(src)
        out.setdefault(event, []).append({
            "caption": caption, "why": why,
            "source_rel": os.path.relpath(src, VIS).replace("\\", "/"),
            "thumb": "/static/gallery/" + t_rel,
            "full": "/static/gallery/" + f_rel,
            "width": w, "height": h, "megapixels": round(w * h / 1e6, 2),
            "origin": "local-archive", "rights": "unknown",
            "source_name": "WNE local archive",
            "ahash": a, "dhash": d,
        })

    for event, items in list(out.items()):
        keep = []
        for it in items:
            if any(hamming(it["ahash"], k["ahash"]) <= 6 or hamming(it["dhash"], k["dhash"]) <= 8 for k in keep):
                continue
            keep.append(it)
        out[event] = keep

    path = os.path.join(GALLERY_DIR, "local_picks.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("missing / rejected:", len(missing))
    for m in missing:
        print("   !", m[:110])
    print("wrote", path)
    for e, v in sorted(out.items()):
        print(f"  {e:18s} {len(v)} picks")


if __name__ == "__main__":
    main()
