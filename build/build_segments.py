#!/usr/bin/env python3
"""Give every Visual Archive event meaningful collection segments.

Two layers:
  1. category_segments - six segments per event category, so all 67 events get
     relevant structure instead of one generic list.
  2. overrides - hand-written segment sets for flagship investigations.
"""
import json, io, sys, re
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = r"M:\WNE\Visual_Archive"
EC = ROOT + r"\event_collections.json"
cfg = json.load(open(EC, encoding="utf-8"))
base_overrides = cfg.get("overrides", {})

CATEGORY_SEGMENTS = {
 "Assassination": [
   ["event-day", "Event day", "Contemporaneous photographs, witnesses, vehicles, immediate locations"],
   ["aftermath", "Aftermath and investigation", "Crime scene, ambulance, investigators, early press"],
   ["suspect", "Subject and associates", "Photographs, aliases, addresses, known associates"],
   ["official-records", "Official records", "Police, coroner, FBI and agency files relating to the killing"],
   ["inquiries", "Official inquiries", "Commissions, coroner inquests, congressional and judicial review"],
   ["legacy", "Legacy and commemoration", "Anniversaries, memorials, documentaries, authorised retellings"]],
 "Military": [
   ["operations", "Operations and campaigns", "Deployments, command, engagements, casualty events"],
   ["units-personnel", "Units and personnel", "Commanders, crews, formations, uniforms, honours"],
   ["equipment", "Equipment and materiel", "Ships, aircraft, armour, ordnance, technical detail"],
   ["official-records", "Official records", "Operational logs, after-action reports, orders, photographs"],
   ["civilian-impact", "Civilian impact", "Casualties, displacement, damage, humanitarian record"],
   ["after-action", "After-action and controversies", "Inquiries, memoirs, corrections, contested accounts"]],
 "Intelligence": [
   ["operational", "Operational activity", "Agents, operations, methods, facilities, tradecraft"],
   ["subjects", "Subjects and targets", "Persons and entities under intelligence interest"],
   ["documents", "Declassified documents", "Released files, memos, cable traffic, agency publications"],
   ["institutions", "Institutions and oversight", "Agency structure, congressional oversight, inspector general"],
   ["leaks-testimony", "Leaks and testimony", "Whistleblowers, confessions, hearings, source testimony"],
   ["contested", "Contested assessments", "Competing official findings and unresolved questions"]],
 "Nuclear": [
   ["programme", "Programme and facilities", "Reactors, facilities, fuel cycles, weapons programmes"],
   ["people", "People and leadership", "Scientists, officials, inspectors, advocates"],
   ["documents", "Programme documents", "Agreements, memos, inspection reports, treaties"],
   ["events", "Key events", "Tests, incidents, strikes, negotiations"],
   ["public-record", "Public record", "Press, protest, publication, official statements"],
   ["disputes", "Disputes and verification", "Inspections, disputes, sanctions, unresolved verification"]],
 "Political": [
   ["campaign", "Campaign and election", "Candidates, rallies, campaigns, results, turnout"],
   ["policy", "Policy and legislation", "Bills, votes, executive action, implementation"],
   ["actors", "Political actors", "Officials, staff, donors, lobbyists, operatives"],
   ["documents", "Documents and records", "Memos, correspondence, registers, disclosure filings"],
   ["press", "Press and public reception", "Coverage, commentary, editorial, protest response"],
   ["consequences", "Consequences and reform", "Outcomes, investigations, changed rules, legacy"]],
 "Human Rights": [
   ["victims", "Victims and witnesses", "Named individuals, testimony, family accounts"],
   ["context", "Historical and legal context", "Prior events, legal framework, definitions"],
   ["operations", "Operations and response", "What happened, who acted, what was ordered"],
   ["investigations", "Investigations and findings", "Commissions, coroners, courts, official reports"],
   ["international", "International response", "Resolutions, sanctions, referrals, statements"],
   ["accountability", "Accountability", "Proceedings, convictions, reforms, unresolved questions"]],
 "Legal": [
   ["proceedings", "Proceedings", "Filings, hearings, rulings, verdicts"],
   ["parties", "Parties and counsel", "Defendants, prosecutors, defence, litigants"],
   ["evidence", "Evidence and exhibits", "Documents, exhibits, testimony, digital records"],
   ["statutory", "Statutory and constitutional basis", "Charges, statutes, jurisdictional questions"],
   ["appeals", "Appeals and enforcement", "Appeals, sentencing, compliance, enforcement action"],
   ["commentary", "Commentary and significance", "Reactions, scholarly assessment, public debate"]],
 "Technology": [
   ["systems", "Systems and products", "Platforms, hardware, software, specifications"],
   ["transfers", "Transfers and licensing", "Export approvals, end users, licences, compliance"],
   ["actors", "Actors and entities", "Companies, agencies, principals, intermediaries"],
   ["documents", "Contractual record", "Agreements, memoranda, congressional letters, filings"],
   ["oversight", "Oversight and review", "Inquiries, audits, export-control actions"],
   ["contested", "Contested assessment", "Disputes over scale, terms, effects, disclosure"]],
 "Economic": [
   ["mechanisms", "Economic mechanisms", "Embargoes, sanctions, pricing, supply, financing"],
   ["actors", "Actors and interests", "States, firms, sectors, beneficiaries, costs"],
   ["data", "Data and measurement", "Trade flows, production figures, employment, revenue"],
   ["records", "Documents and filings", "Statutes, agreements, corporate filings, customs records"],
   ["effects", "Effects on communities", "Price, supply, development and regional consequences"],
   ["disputes", "Disputes and reassessment", "Criticism, revision, policy reversal, unresolved questions"]],
 "Media": [
   ["ownership", "Ownership and control", "Conglomeration, ownership chains, licensing, editorial control"],
   ["editorial", "Editorial direction", "Slate, coverage decisions, framing, omissions, corrections"],
   ["distribution", "Distribution and reach", "Broadcast, print, syndication, platform, audience metrics"],
   ["pressure", "Pressure and suppression", "Legal threats, pressure campaigns, blackouts, leaks"],
   ["counter-narrative", "Counter-narrative and correction", "Pushback, alternative reporting, retractions"],
   ["analysis", "Analysis and legacy", "Criticism, investigations into the industry, retrospective work"]],
 "History": [
   ["background", "Background and causes", "Origins, conditions, actors, long-term pressures"],
   ["phase-one", "Phase one", "Opening moves, formative period, initial developments"],
   ["phase-two", "Phase two", "Turning points, escalation, decisive moments"],
   ["settlement", "Settlement and aftermath", "Outcome, rebuilding, demobilisation, displacement"],
   ["records", "Primary records", "Archives, treaties, photographs, official and private papers"],
   ["memory", "Memory and historiography", "Commemoration, contested accounts, later scholarship"]],
 "Foreign Policy": [
   ["bilateral", "Bilateral relationships", "Leaders, summits, corridors of communication"],
   ["multilateral", "Multilateral frameworks", "Organisations, resolutions, treaty regimes, coalitions"],
   ["sanctions", "Sanctions and economic measures", "Designations, exemptions, enforcement, evasion"],
   ["documents", "Primary documents", "Cables, memoranda, statements, joint declarations"],
   ["field", "Field conditions", "On-the-ground reporting, humanitarian and operational record"],
   ["assessment", "Assessment and disputes", "Competing analyses, effectiveness, unresolved questions"]],
 "Attack": [
   ["planning", "Planning and preparation", "Organising, intent, targets, warnings"],
   ["execution", "Execution", "Timeline of the attack, method, immediate aftermath"],
   ["victims", "Victims", "Named dead and injured, accounts, family testimony"],
   ["investigation", "Investigation", "Services, inquiries, evidence, findings"],
   ["response", "Response", "Emergency response, prosecution, policy response"],
   ["aftermath", "Aftermath and legacy", "Consequences, commemoration, later developments"]],
 "Strategic": [
   ["assets", "Assets and access", "Ports, bases, installations, routes, logistics"],
   ["agreements", "Agreements and access terms", "Treaties, memoranda, status-of-force arrangements"],
   ["operations", "Operations and use", "Movements, sorties, exercises, escalations"],
   ["records", "Documentary record", "Plans, orders, correspondence, disclosures"],
   ["partners", "Partners and disputes", "Allies, objections, competing claims"],
   ["assessment", "Assessment and consequences", "Effectiveness, precedent, unresolved issues"]],
}

# Flagship events: hand-written segments (id, name, scope)
FLAGSHIP = {
 "jfk": [
   ["1963-11-22", "November 22, 1963 — motorcade and Dealey Plaza", "Motorcade route, Elm Street, Dealey Plaza, Texas School Book Depository, Triple Underpass, bystanders, Zapruder/Nix/Muchmore films"],
   ["dealey-then-now", "Dealey Plaza — then and now", "Historic and modern views, street-level and aerial imagery, camera positions"],
   ["warren", "Warren Commission", "Exhibits, testimony, FBI and Secret Service reports, ballistics, autopsy, exhibits CE-1 to CE-258"],
   ["fbi-secret-service", "FBI and Secret Service", "Investigation files, protection detail, internal reports, later releases"],
   ["church-hsca", "Church Committee and HSCA", "Congressional investigations, acoustic evidence, organised-crime and intelligence angles"],
   ["journalists-artists", "Press, photographers, film", "Eyewitness films, press photography, oral histories, newsreels"]],
 "uss-liberty": [
   ["1967-06-08", "June 8, 1967 — the attack", "Maneuvering, the attack itself, damage, casualties, the two hours after"],
   ["manning-board", "Manning Board and Part 1 inquiry", "Fourth Estate Board of Inquiry, Part 1 hearing, Part 2 limited inquiry"],
   ["naval-investigation", "Naval investigations", "Court of Inquiry, Navy reports, technical reconstruction"],
   ["israeli-inquiry", "Israeli investigations", "Rabin inquiry, Meridor commission, Israeli accounts"],
   ["veterans-testimony", "Veterans and witnesses", "USS Liberty Veterans Association, Medal of Honor recipients, crew testimony"],
   ["legal-aftermath", "Legal and political aftermath", "Apologies, arbitration, congressional action, reconciliation efforts"]],
 "mlk": [
   ["1968-04-04", "April 4, 1968 — the assassination", "Memphis, Lorraine Motel, balcony, the shooting, aftermath"],
   ["murder-trial", "Murder trial and conviction", "Trial, Ray trial, James Earl Ray conviction and appeals"],
   ["civil-rights", "Civil rights movement context", "Marches, sit-ins, SCLC, Black Power, the wider movement"],
   ["surveillance", "Surveillance and COINTELPRO", "FBI and CIA files, church deconfliction, field-office records"],
   ["aftermath", "Aftermath and division", "Fair Housing Act, 1968 Act, urban unrest, coalition fracture"],
   ["legacy", "Legacy and commemoration", "Memorials, annual commemorations, documentaries, streets renamed"]],
 "israel-1948": [
   ["pre-1948", "Palestine before 1948", "Late Mandate, immigration, communal violence, Arab Revolt"],
   ["declaration", "Balfour Declaration and recognition", "Balfour text, Rothschild correspondence, recognition, UN partition"],
   ["war-1948", "1948 war", "Fronts, 1948 battles, Deir Yassin, ethnic cleansing, displacement"],
   ["nakam", "Post-war retaliation and Nakam", "Nakam group, 1945-46 organisation, Palmach units, retribution actions"],
   ["refugees", "Refugees and displacement", "Arab and Jewish displacement, refugee camps, 1949 onward"],
   ["aftermath", "Aftermath and legacy", "Occupation, refugees, early state-building, contested memory"]],
 "numec": [
   ["programme", "The NUMEC programme", "Oren and the plutonium purchase, intermediaries, front companies"],
   ["facilities", "Facilities", "Dimona reactor, Yongbyon and the plutonium shipment, timelines"],
   ["evidence", "Documentary evidence", "Mossad involvement, Israeli documents, congressional and intelligence records"],
   ["washington", "Washington dimension", "Executive branch awareness, CIA and NSC records, congressional inquiries"],
   ["aftermath", "Aftermath", "The 1978 memorandum, congressional reporting, continued denials"],
   ["assessment", "Assessment and disputes", "What is documented, what remains contested, responsible parties"]],
 "iran-contra": [
   ["operation", "Operation Staunch and the network", "Contra supply, third-country hosts, private donors"],
   ["beirut", "1983 Beirut bombings", "Marine barracks, intelligence links, National Security Archive findings"],
   ["whitehouse", "White House and Poindexter", "Staff roles, NSC, the destruction of records, testimony"],
   ["investigation", "Investigations", "Tower Commission, Walsh, Independent Counsel, Congress"],
   ["iran-arms", "Iran arms sales", "Israel-Iran pipeline, the official account and the congressional findings"],
   ["legacy", "Consequences and legacy", "Executive privilege, covert-operations reform, normalised covert action"]],
 "watergate": [
   ["break-in", "June 1972 break-in", "The burglary, the DNC, surveillance, the first headlines"],
   ["cover-up", "Cover-up and obstruction", "Saturday Night Massacre, Dean, Moxley, Haldeman and Ehrlichman, Stone"],
   ["investigation", "Investigations", "Sampson, Archambault, Bernstein and Woodward, Senate Watergate, House Judiciary"],
   ["documents", "Tapes and documents", "White House recordings, FBI records, the smoking-gun segments"],
   ["resignation", "Resignation and pardon", "Nixon resignation, Ford pardon, the aftermath"],
   ["legacy", "Legacy", "Reform, open government, the limits of congressional oversight, later journalism"]],
 "gwot": [
   ["2001-09-11", "September 11, 2001", "The four flights, the towers, the Pentagon, the field, immediate response"],
   ["investigations", "Official investigations", "9/11 Commission, 9/11 Inquiry staff monograph, Moussaoui, military commissions"],
   ["response", "Response", "Afghanistan, Iraq, Operation Enduring Freedom, surveillance state build-out"],
   ["aftermath", "Aftermath and consequences", "PATRIOT Act, detention, extraordinary rendition, casualties"],
   ["evidence", "Evidence and contested findings", "What is established, contested, and officially unexplained"],
   ["legacy", "Legacy and criticism", "Detention policy, torture debate, whistleblowers, retrospective investigations"]],
 "media-influence": [
   ["ownership", "Ownership and consolidation", "Conglomeration, chains, cross-ownership, deregulation"],
   ["framing", "Framing and slant", "Agenda-setting, issue selection, editorial direction, omissions"],
   ["pressure", "Pressure and suppression", "Planted stories, pressure on advertisers, government liaison"],
   ["counter", "Counter-narrative", "Alternative outlets, independent media, satire, documentary"],
   ["retraction", "Corrections and retractions", "Retracted stories, fake news, fact-check corrections"],
   ["critique", "Critique and legacy", "Chomsky, the Frankfurt School, media criticism, current reassessment"]],
 "government-influence": [
   ["mechanisms", "Mechanisms of influence", "Lobbying, campaign finance, PACs, soft power, placement"],
   ["actors", "Actors", "Organisations, donors, lobbyists, officials, foreign principals"],
   ["cases", "Cases", "Documented influence operations, prosecutions, congressional inquiries"],
   ["documents", "Documentary record", "Filings, FARA records, correspondence, disclosure"],
   ["countermeasures", "Countermeasures and disclosure", "Lobbying reform, FARA, ethics rules, investigations"],
   ["assessment", "Assessment", "What is documented, what is contested, what remains unproven"]],
 "truman-letter-bomb": [
   ["allegation", "The allegation", "1947 plot allegation, the organisational claims, the individuals named"],
   ["investigations", "Investigations", "FBI and Secret Service work, congressional and state inquiries"],
   ["findings", "Official findings", "What agencies concluded and on what evidence"],
   ["aftermath", "Aftermath", "Effect on Jewish-American relations, media coverage, later claims"],
   ["evidence", "Evidence assessment", "Documented, contested, and unsupported elements"],
   ["legacy", "Legacy and historiography", "Later scholarship, declassified files, unresolved questions"]],
 "meyer-lansky": [
   ["havana", "Havana and the casinos", "Hotel Nacional, Riviera, Sans Souci, Batista-era casino operations"],
   ["burgundy", "The Burgundy Group", "Casino control, the Kefauver Committee, Meyer and Lansky in Cuba"],
   ["israel", "Israel connection", "Lansky's documented work in the 1950s Israeli intelligence apparatus"],
   ["vegas", "Las Vegas years", "Flamingo, Caesars, Stardust, Riviera, the Strip acquisitions"],
   ["investigation", "Investigations and prosecutions", "Kefauver Committee, Senate, Israeli Knesset inquiry"],
   ["legacy", "Legacy", "How Lansky's network is described, contested claims, documentary retellings"]],
 "python-doc" if False else "sabra-shatila": [
   ["1982-04-09", "April 9, 1982 — the massacre", "The camp, the sequence, the killings, the aftermath"],
   ["context", "Context of the war", "1982 Lebanon invasion, PLO presence, the siege of Beirut"],
   ["investigation", "Israeli investigations", "Kahan Commission, the Agranat Report"],
   ["findings", "Findings and responsibility", "What the commission concluded, direct and indirect responsibility"],
   ["aftermath", "Aftermath", "Georges Cormier dossier, Lebanese allegations, hostage negotiations"],
   ["legacy", "Legacy and contested memory", "Later legal actions, academic debate, commemoration disputes"]],
}

# ---- apply
cfg["category_segments"] = CATEGORY_SEGMENTS
merged = dict(base_overrides)
for eid, segs in FLAGSHIP.items():
    merged[eid] = segs
cfg["overrides"] = merged
cfg["schema"] = "wne.event-collections.v2"
cfg["notes"] = ("Every event inherits six segments from its category. Flagship investigations carry "
                "hand-written segment sets. Segment ids are stable and safe to use as API keys.")

json.dump(cfg, open(EC, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# ---- verify against the app
app = open(ROOT + r"\app.py", encoding="utf-8").read()
block = re.search(r"EVENTS = \[(.*?)\n\]", app, re.S).group(1)
evs = re.findall(r"\('([a-z0-9\-]+)','((?:[^'\\]|\\.)*)',(\d{4}),'([^']+)'\)", block)
cats = {}
for eid, name, year, cat in evs:
    cats[eid] = cat

missing_cat = sorted({c for c in cats.values() if c not in CATEGORY_SEGMENTS})
print("events:", len(evs))
print("categories:", sorted(set(cats.values())))
print("categories WITHOUT segment set:", missing_cat)
print("overrides:", len(merged), "->", sorted(merged))
no_override = [e for e in cats if e not in merged]
print("events using category segments:", len(no_override))
