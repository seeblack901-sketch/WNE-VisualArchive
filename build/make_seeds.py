#!/usr/bin/env python3
"""Build crawl seeds from the nexus workbook + the research pass.

Each event gets:
  queries    - search phrases, most distinctive first
  vocab      - terms a candidate title must contain
  required   - terms that must ALL be present (used when the event name is unambiguous)
"""
import json, os, re, sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Hand-curated: iconic subjects from the research pass, per event.
HAND = {
 "iran-contra": {
   "queries": ["Oliver North mug shot", "John Poindexter official Navy photograph",
               "Iran-Contra affair Reagan Oval Office address", "Tower Commission report Reagan Cabinet Room",
               "William Casey CIA director", "Lawrence Walsh independent counsel",
               "Nicaragua Contra rebels 1980s", "Eugene Hasenfus press conference",
               "Bush pardons Iran-Contra 1992 Oval Office", "Reagan Iran arms address 1986"],
   "required": ["north"], "extra_required": ["poindexter"]},
 "pollard": {
   "queries": ["Jonathan Pollard Navy analyst portrait", "Pollard videoframe surveillance 1985",
               "Israeli embassy Washington November 1985", "Aviem Sella Lekem",
               "Rafi Eitan", "Pollard life sentence sentencing 1987",
               "Pollard release 2015 Ben Gurion airport", "Pollard clemency demonstration signs",
               "Jonathan Pollard"],
   "required": ["pollard"]},
 "aipac-franklin": {
   "queries": ["AIPAC headquarters Mount Vernon Triangle Washington",
               "AIPAC protest 2005 Washington conference", "Jane Harman official portrait Congress",
               "FBI raid AIPAC offices 2004", "T. S. Ellis III court Eastern District Virginia",
               "House Intelligence Committee chairman 2009", "Israeli Embassy Washington"],
   "required": [], "extra_required": []},
 "gwot": {
   "queries": ["World Trade Center September 11 2001 fire", "Pentagon attack September 11 2001",
               "United Airlines Flight 93 crash site Shanksville", "American Airlines Flight 77 Pentagon memorial",
               "9/11 Commission hearing Ashburn", "Camp X-Ray Guantanamo mesh cages",
               "Patriot Act signing Bush Oval Office 2001", "Tribute in Light September 11 2002",
               "Firefighter World Trade Center rescue", "Ground Zero rescue September 2001"],
   "required": []},
 "media-influence": {
   "queries": ["Israel on Campus Coalition", "Canary Mission", "Fox News Channel studio New York",
               "Amdocs Israel office", "Comverse Infosys", "TikTok headquarters Beijing ByteDance",
               "House vote TikTok April 2024", "Rupert Murdoch", "Summner Redstone media ownership"],
   "required": []},
 "government-influence": {
   "queries": ["AIPAC annual policy conference", "AIPAC lobbyist badge",
               "Abraham Accords signing White House 2020", "Douglas Feith Pentagon briefing",
               "Anti-BDS law signing Texas capitol", "Jewish Agency for Israel Jerusalem",
               "Jane Harman", "Israeli ambassador United Nations General Assembly"],
   "required": []},
 "israel-1948": {
   "queries": ["Deir Yassin 1948", "David Ben Gurion 1948 declaration",
               "Arab refugee camp 1949 Palestine", "Haganah 1948",
               "UN partition vote 1947", "Balfour Declaration 1917 letter",
               "Israeli War of Independence 1948", "Palmach brigade 1948",
               "Goldsmith of Tel Aviv 1948", "1948 Arab Israeli war"],
   "required": []},
 "numec": {
   "queries": ["Zalman Shapiro nuclear", "NUMEC", "Apollo Pennsylvania nuclear",
               "Nuclear Materials and Equipment Corporation", "Rafi Eitan Dimona",
               "Dimona nuclear reactor Israel", "enriched uranium inventory shortfall"],
   "required": []},
 "aipac-campaign": {
   "queries": ["American Zionist Committee for Public Affairs", "AIPAC name change 1959 letter",
               "J. William Fulbright Senate Foreign Relations", "Near East Report Kenen newsletter",
               "AIPAC Washington K Street office", "Foreign Agents Registration Act 1962 order",
               "Qibya 1953", "American Zionist Council"],
   "required": []},
 "kadish-espionage": {
   "queries": ["Ben-Ami Kadish", "Picatinny Arsenal Dover New Jersey",
               "Yosef Yagur", "Israeli Consulate General New York 1980s",
               "Patriot missile 1980s Army", "F-15 export variant Israel",
               "unregistered agent Israel guilty plea"],
   "required": []},
 "counterculture": {
   "queries": ["Haight Ashbury 1967 San Francisco", "Human Be-In Golden Gate Park 1967",
               "Summer of Love 1967 poster", "Woodstock 1969 crowd Max Yasgur farm",
               "March on the Pentagon 1967", "Moratorium march October 1969 Washington",
               "1968 Democratic National Convention Chicago Grant Park",
               "Columbia University protests 1968 Hamilton Hall", "Kent State shootings May 4 1970",
               "Black Panther Party Huey Newton 1967", "Chicano Moratorium 1970 Whittier Boulevard",
               "Diggers Free Store Haight Street"],
   "required": []},
 "meyer-lansky": {
   "queries": ["Meyer Lansky Havana", "Meyer Lansky Cuba casinos", "Hotel Nacional de Cuba 1950s",
               "Fulgencio Batista 1938 Cuba", "Flamingo Hotel Las Vegas 1946",
               "Meyer Lansky Senate hearing Kefauver"],
   "required": []},
 "mlk": {
   "queries": ["Martin Luther King Jr 1963 March on Washington", "Martin Luther King Lorraine Motel 1968",
               "Selma Edmund Pettus Bridge 1965", "Martin Luther King assassination 1968 Memphis",
               "Fred Hampton 1969 Grant Park rally"],
   "required": []},
 "jfk": {
   "queries": ["John F Kennedy motorcade Dallas 1963", "Dealey Plaza November 1963",
               "Warren Commission hearing 1964", "Lee Harvey Oswald mugshot",
               "John F Kennedy assassination motorcade Secret Service",
               "JFK funeral procession 1963"],
   "required": []},
 "watergate": {
   "queries": ["Watergate Senate hearing 1973", "John Dean Watergate testimony",
               "Saturday Night Massacre 1973", "Richard Nixon resignation letter 1974",
               "Nixon Oval Office address 1974", "Watergate burglars 1972"],
   "required": []},
}

# The workbook gives every event a research angle; use it to widen the vocab.
DB = r"M:\WNE\Visual_Archive\data\archive.sqlite3"
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
angles = {}
for r in con.execute("SELECT name, angle, wne_event_id FROM nexus_events WHERE wne_event_id IS NOT NULL"):
    angles.setdefault(r["wne_event_id"], []).append((r["name"], r["angle"]))
names = {}
for r in con.execute("SELECT wne_event_id, name FROM nexus_events WHERE wne_event_id IS NOT NULL"):
    names.setdefault(r["wne_event_id"], []).append(r["name"])
con.close()


def build(event_id, spec):
    vocab = set()
    required = [r.lower() for r in spec.get("required", [])]
    for nm, ang in angles.get(event_id, [])[:8]:
        vocab |= set(re.findall(r"[A-Za-z][A-Za-z'-]{3,}", nm))
        vocab |= set(re.findall(r"[A-Za-z][A-Za-z'-]{3,}", ang or ""))
    for q in spec.get("queries", []):
        vocab |= set(re.findall(r"[A-Za-z][A-Za-z'-]{3,}", q))
    vocab = {v.lower() for v in vocab if len(v) > 3}
    queries = list(spec.get("queries", []))
    # add workbook-derived queries for widening
    for nm, ang in angles.get(event_id, [])[:6]:
        if nm and nm.lower() not in {q.lower() for q in queries}:
            queries.append(nm)
    return {"queries": queries, "vocab": sorted(vocab), "required": required}


seeds = {eid: build(eid, spec) for eid, spec in HAND.items()}
out = r"M:\WNE\Visual_Archive\build\crawl_seeds.json"
json.dump(seeds, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("wrote", out)
for eid, s in seeds.items():
    print(f"  {eid:22s} queries={len(s['queries']):<3} vocab={len(s['vocab']):<3} required={s['required']}")
