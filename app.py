"""WNE Visual Archive: local-first evidence catalog, no automatic web scraping."""
from __future__ import annotations
import base64, hashlib, json, mimetypes, os, random, re, shutil, sqlite3, ssl, subprocess, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
import media_pipeline as mediapipe
import connectors as connmod

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('WNE_ARCHIVE_DATA', str(ROOT / 'data'))).resolve()
ORIGINALS = DATA / 'originals'; THUMBS = DATA / 'thumbs'; DB = DATA / 'archive.sqlite3'
ATLAS_FILE = ROOT / 'investigation_atlas.json'
REGISTRY_FILE = ROOT / 'link_registry.json'
EVENT_SOURCES_FILE = ROOT / 'event_sources.json'

def _load_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {}

LINK_REGISTRY = _load_json(REGISTRY_FILE)
EVENT_SOURCES = _load_json(EVENT_SOURCES_FILE)

# Legacy discovery ids map onto the shared link registry so one file governs every URL.
LEGACY_SOURCE_ID = {
 'loc':'loc','commons':'commons','internetarchive':'internetarchive','aic':'aic','cleveland':'cleveland',
 'europeana':'europeana','smithsonian':'smithsonian','nypl':'nypl','nara':'nara-catalog','fbi':'fbi-vault',
 'navy':'navy','dvids':'dvids','sixthfloor':'sixth-floor','texas':'portal-texas','ferrell':'ferrell',
 'king':'king-center','schomburg':'schomburg','nli':'nli','un':'un-library','iwm':'iwm','pathe':'pathe',
 'cspan':'cspan','ap':'ap-archive','getty':'getty'
}

def registry_source(source_id):
    entry=(LINK_REGISTRY.get('sources') or {}).get(source_id) or {}
    return entry

def registry_url(source_id, fallback=''):
    entry=registry_source(source_id)
    return entry.get('url') or fallback

def registry_search_url(source_id, fallback=''):
    entry=registry_source(source_id)
    return entry.get('search_url') or fallback

def retired_sources():
    return LINK_REGISTRY.get('retired') or {}
for p in (DATA, ORIGINALS, THUMBS): p.mkdir(parents=True, exist_ok=True)
app = FastAPI(title='Visual Archive', version='2.9.0')
# Local WebP derivative cache. Never stores original archival files.
MEDIA_CACHE = DATA / 'derivatives'
MEDIA_CACHE.mkdir(parents=True, exist_ok=True)
app.mount('/deriv', StaticFiles(directory=MEDIA_CACHE), name='deriv')
app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')
# Image Desk output (derivatives only; originals are never written)
import desk as deskmod
DESK_OUT = DATA / 'display_variants'
DESK_OUT.mkdir(parents=True, exist_ok=True)
app.mount('/desk', StaticFiles(directory=DESK_OUT), name='desk')

EVENTS = [
('jfk','JFK / Dealey Plaza',1963,'Assassination'),('uss-liberty','USS Liberty',1967,'Military'),
('john-gunther-dean','John Gunther Dean assassination attempt',1980,'Intelligence'),
('uss-cole','USS Cole',2000,'Military'),('oklahoma-city','Oklahoma City bombing',1995,'Attack'),
('israel-1948','1948 founding of Israel and Palestine war',1948,'History'),
('mlk','Martin Luther King Jr. assassination',1968,'Assassination'),
('rfk','Robert F. Kennedy assassination',1968,'Assassination'),
('malcolm-x','Malcolm X assassination',1965,'Assassination'),
('pollard','Jonathan Pollard espionage case',1985,'Intelligence'),
('lewin','Monica Lewinsky / Clinton investigation',1998,'Political'),
('charlie-kirk','Charlie Kirk assassination',2025,'Assassination'),
('bernadotte','Folke Bernadotte assassination',1948,'Assassination'),
('king-david','King David Hotel bombing',1946,'Attack'),
('beirut-embassy','1983 Beirut U.S. Embassy bombing',1983,'Attack'),
('ruby-oswald','Jack Ruby shooting Lee Harvey Oswald',1963,'Assassination'),
('meyer-lansky','Meyer Lansky: Cuba and Israel',1970,'Intelligence'),
('truman-letter-bomb','Alleged 1947 Truman letter-bomb plot',1947,'Intelligence'),
('numec','NUMEC uranium affair',1965,'Nuclear'),
('truman-recognition','Truman recognition of Israel',1948,'Political'),
('suez-crisis','1956 Suez Crisis',1956,'Military'),
('dimona-kennedy','Kennedy vs Ben-Gurion over Dimona',1962,'Nuclear'),
('six-day-war','1967 Six-Day War and U.S. intelligence',1967,'Military'),
('nickel-grass','Operation Nickel Grass 1973 airlift',1973,'Military'),
('oil-embargo-1973','1973 Arab oil embargo',1973,'Economic'),
('iran-arms-israel','Israeli arms and intelligence transfers to Iran',1980,'Intelligence'),
('osirak','Israel bombing of Osirak reactor',1981,'Military'),
('lebanon-1982','1982 Israeli invasion of Lebanon',1982,'Military'),
('sabra-shatila','Sabra and Shatila massacre',1982,'Human Rights'),
('tunis-bombing','1985 Israeli bombing of PLO HQ in Tunis',1985,'Military'),
('iran-contra','Iran-Contra affair',1986,'Intelligence'),
('fllf-lebanon','FLLF and Israeli intelligence in Lebanon',1980,'Intelligence'),
('phalcon-china','Israeli-Chinese Phalcon radar deal',1998,'Technology'),
('china-tech-transfers','Israeli military technology transfers to China',1990,'Technology'),
('harpy-drone','Harpy drone controversy',2004,'Technology'),
('venezuela-f16','Venezuelan F-16 upgrade controversy',2005,'Technology'),
('south-africa-arms','Israeli arms sales to apartheid South Africa',1976,'Military'),
('promis','PROMIS software controversy',1982,'Intelligence'),
('robert-maxwell','Robert Maxwell intelligence connection',1991,'Intelligence'),
('defense-industrial','U.S.-Israeli defense-industrial relationship',1990,'Technology'),
('aipac-franklin','AIPAC-Larry Franklin espionage investigation',2004,'Intelligence'),
('aipac-prosecution','AIPAC espionage prosecution',2005,'Legal'),
('bush-shamir-loans','1991 Bush-Shamir loan guarantee confrontation',1991,'Political'),
('jerusalem-embassy-act','Jerusalem Embassy Act and embassy move',2017,'Political'),
('netanyahu-congress','Netanyahu 2015 address to Congress',2015,'Political'),
('jcpoa','Iran nuclear agreement controversy',2015,'Nuclear'),
('aipac-campaign','AIPAC and campaign politics',1990,'Political'),
('christian-zionism','American evangelical and Christian Zionist movement',1980,'Political'),
('reassessment-1975','1975 U.S. policy reassessment toward Israel',1975,'Political'),
('awacs-saudi','1982 AWACS and Saudi Arabia controversy',1981,'Military'),
('rachel-corrie','Rachel Corrie killing',2003,'Human Rights'),
('lebanon-2006','2006 Lebanon War and U.S. diplomacy',2006,'Military'),
('gaza-flotilla','2010 Gaza flotilla raid and Furkan Dogan',2010,'Human Rights'),
('abu-akleh','Killing of Shireen Abu Akleh',2022,'Human Rights'),
('wck-killings','World Central Kitchen killings',2024,'Human Rights'),
('eygi-killing','Killing of Aysenur Ezgi Eygi',2024,'Human Rights'),
('gaza-weapons','U.S. weapons supplied during Gaza war',2023,'Military'),
('haifa-port','Haifa port and U.S. military access',2019,'Strategic'),
('kadish-espionage','Ben-Ami Kadish espionage case',2008,'Intelligence'),
('watergate','Watergate saga',1972,'Political'),
('amdocs-lewinsky','Amdocs and Monica Lewinsky era',1998,'Intelligence'),
('media-influence','Media influence and narrative control',1990,'Media'),
('government-influence','Influence in American government and politics',1990,'Political'),
('americans-killed','Americans killed or harmed in foreign conflicts',2000,'Human Rights'),
('israel-china','Israel–China technology transfers',1996,'Technology'),
('gwot','9/11 and the Global War on Terror',2001,'Military'),
('israel-russia-sanctions','Israel and Russia sanctions policy',2022,'Foreign Policy')]
INCIDENT_TIERS = {
 'Tier 0': ['jfk','uss-liberty','watergate','amdocs-lewinsky','media-influence','government-influence','americans-killed','israel-china','gwot','israel-russia-sanctions'],
 'Tier 1': ['rfk','mlk','malcolm-x','pollard','numec','iran-contra','beirut-embassy','fllf-lebanon','john-gunther-dean'],
 'Tier 2': ['promis','robert-maxwell','truman-letter-bomb'],
 'Tier 3': ['aipac-franklin','aipac-prosecution','bush-shamir-loans','jerusalem-embassy-act','netanyahu-congress','jcpoa','aipac-campaign','christian-zionism','reassessment-1975','awacs-saudi'],
 'Tier 4': ['rachel-corrie','lebanon-2006','gaza-flotilla','abu-akleh','wck-killings','eygi-killing','gaza-weapons','haifa-port']
}
FEATURED_TOPICS = [
 {'id':'jfk','title':'JFK Assassination','image':'/static/featured/va_jfk_00001_.png'},
 {'id':'uss-liberty','title':'USS Liberty','image':'/static/featured/va_ussliberty_00001_.png'},
 {'id':'watergate','title':'Watergate Saga','image':'/static/featured/va_watergate_00001_.png'},
 {'id':'amdocs-lewinsky','title':'Amdocs / Monica Lewinsky Era','image':'/static/featured/va_amdocs_00001_.png'},
 {'id':'media-influence','title':'Media Influence and Narrative Control','image':'/static/featured/va_media_influence_00001_.png'},
 {'id':'government-influence','title':'Influence in American Government and Politics','image':'/static/featured/va_government_influence_00001_.png'},
 {'id':'americans-killed','title':'Americans Killed or Harmed Abroad','image':'/static/featured/va_americans_killed_00001_.png'},
 {'id':'israel-china','title':'Israel–China Technology Transfers','image':'/static/featured/va_israelchina_00001_.png'},
 {'id':'gwot','title':'9/11 and the Global War on Terror','image':'/static/featured/va_gwot_00001_.png'},
 {'id':'israel-russia-sanctions','title':'Israel and Russia: sanctions, Ukraine, and Syria','image':'/static/featured/va_israel_russia_00001_.png'}
]

def _priority_tier(event_id):
    return next((tier for tier, ids in INCIDENT_TIERS.items() if event_id in ids), None)

def _atlas_config():
    try:
        return json.loads(ATLAS_FILE.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(503, 'Investigation Atlas configuration unavailable') from exc

@app.get('/api/incidents')
def incidents(tier:str=''):
    out=[]
    for eid,name,year,category in EVENTS:
        t=_priority_tier(eid)
        out.append({'id':eid,'name':name,'year':year,'category':category,'tier':t,
                    'priority_tier':t,'featured':eid in {x['id'] for x in FEATURED_TOPICS},
                    'research_status':'catalog_scaffold'})
    if tier: out=[x for x in out if x['priority_tier']==tier]
    return out

@app.get('/api/atlas')
def investigation_atlas(q:str='', group:str='', limit:int=200):
    """Return a searchable hierarchy with coverage counts, never implied findings."""
    limit=max(1,min(limit,500))
    config=_atlas_config()
    configured_groups=config.get('groups', [])
    if group and group not in {g.get('id') for g in configured_groups}:
        raise HTTPException(404, 'Unknown Atlas group')
    query=q.strip().casefold()
    with connect() as c:
        event_rows={r['id']:dict(r) for r in c.execute('SELECT id,name,year,category FROM events')}
        asset_counts={r['event_id']:r['n'] for r in c.execute('SELECT event_id,COUNT(*) n FROM assets GROUP BY event_id')}
        candidate_counts={r['event_id']:r['n'] for r in c.execute('SELECT event_id,COUNT(*) n FROM candidates GROUP BY event_id')}
        total_assets=c.execute('SELECT COUNT(*) FROM assets').fetchone()[0]
        total_candidates=c.execute('SELECT COUNT(*) FROM candidates').fetchone()[0]
    lead_rows={x['id']:x for x in config.get('research_leads', [])}
    groups=[]
    flat_events=[]
    flat_leads=[]
    for g in configured_groups:
        if group and g['id']!=group:
            continue
        items=[]
        for event_id in g.get('event_ids', []):
            event=event_rows.get(event_id)
            if not event:
                continue
            item={**event,'id':event_id,'record_type':'event','group_id':g['id'],
                  'priority_tier':_priority_tier(event_id),'featured':event_id in {x['id'] for x in FEATURED_TOPICS},
                  'research_status':'catalog_scaffold','claim_status':'unassessed',
                  'assets':asset_counts.get(event_id,0),'candidates':candidate_counts.get(event_id,0)}
            if query and query not in ' '.join(str(item.get(k,'')) for k in ('id','name','category','year')).casefold():
                continue
            items.append(item);flat_events.append(item)
        for lead_id in g.get('research_lead_ids', []):
            lead=lead_rows.get(lead_id)
            if not lead:
                continue
            item={**lead,'record_type':'research_lead','group_id':g['id']}
            if query and query not in ' '.join(str(item.get(k,'')) for k in ('id','title','period','question','status')).casefold():
                continue
            items.append(item);flat_leads.append(item)
        groups.append({'id':g['id'],'title':g['title'],'description':g['description'],
                       'items':items,'count':len(items)})
    return {'schema':config.get('schema'),'title':config.get('title'),
            'editorial_note':config.get('editorial_note'), 'query':q, 'active_group':group or None,
            'groups':groups,'items':(flat_events+flat_leads)[:limit],
            'research_leads':flat_leads[:limit], 'total_events':len(event_rows),
            'total_research_leads':len(lead_rows),'total_assets':total_assets,
            'total_candidates':total_candidates,'original_downloads':0,'read_only':True}

_FEATURE_CACHE = {}
def _cache_get(key, ttl=60):
    import time
    v=_FEATURE_CACHE.get(key)
    if v and time.monotonic()-v[0]<ttl: return v[1]
    return None
def _cache_set(key,value):
    import time
    _FEATURE_CACHE[key]=(time.monotonic(),value)

@app.get('/api/featured')
def featured():
    """Curated front-page boards. Derived from the Atlas so the two can never drift."""
    cached=_cache_get('featured')
    if cached is not None: return cached
    config=_atlas_config()
    featured_ids=[]
    for g in config.get('groups', []):
        if g.get('id')=='featured': featured_ids=g.get('event_ids', [])
    boards=[]
    for eid in featured_ids:
        event=next((e for e in EVENTS if e[0]==eid),None)
        if not event: continue
        art=next((x for x in FEATURED_TOPICS if x['id']==eid),None)
        boards.append({'id':eid,'title':(art or {}).get('title',event[1]),'name':event[1],'year':event[2],
                       'image':(art or {}).get('image'),
                       'cover_type':'illustrative_concept_art','evidence_asset':False,
                       'image_label':'Illustrative concept art — not archival evidence'})
    value={'featured':boards,'read_only':True,'source':'Visual Archive evidence boards','cache':'memory',
           'count':len(boards),'note':'Cover art is illustrative. It is never presented as archival evidence.'}
    _cache_set('featured',value)
    return value

@app.get('/api/map/next')
def map_next():
    return {
        'schema':'wne.visual-archive.map.v1','current_version':app.version,'port':18904,
        'milestones':[
            {'id':'release-2.9','title':'Foundation repair: link health, provider resilience, per-event routing','status':'active','endpoints':['/api/link-registry','/api/providers/health','/api/events/{event_id}/sources','/api/atlas']},
            {'id':'release-3.0','title':'Text layer: articles, quotes, claims with full-text search','status':'planned','endpoints':['/api/articles','/api/quotes','/api/claims','/api/phrase-timeline']},
            {'id':'release-3.1','title':'Video, OCR and image intelligence','status':'planned','endpoints':['/api/assets','/api/transcripts']},
            {'id':'release-3.2','title':'Geography and evidence relationship graph','status':'planned','endpoints':['/api/spatial/export/{event_id}','/api/graph/{event_id}']},
            {'id':'release-3.3','title':'Interface rebuild and WNE engine integrations','status':'planned','endpoints':['/api/export/dossier/{event_id}','/api/integration/ping']}
        ],
        'read_only':True,'original_media_auto_download':False}

@app.get('/api/synthesis/timeline')
def synthesis_timeline():
    """Chronological spine for Timeline and Story Engine. Same source of truth as the Atlas."""
    items=[]
    for eid,name,year,category in EVENTS:
        tier=_priority_tier(eid)
        image=next((x['image'] for x in FEATURED_TOPICS if x['id']==eid),None)
        items.append({'id':eid,'name':name,'year':year,'category':category,'priority_tier':tier,
                      'featured':eid in {x['id'] for x in FEATURED_TOPICS},'featured_image':image,
                      'research_status':'catalog_scaffold','claim_status':'unassessed'})
    items.sort(key=lambda x:(x['year'] or 0,x['priority_tier'] or 'Unranked',x['name']))
    return {'schema':'wne.visual-archive.timeline.v1','items':items,'count':len(items),'read_only':True}

@app.get('/api/synthesis/story')
def synthesis_story():
    """Story Engine chapters built from the featured boards."""
    chapters=[]
    for f in featured().get('featured', []):
        try:
            d=dossier(f['id'])
            chapters.append({'id':f['id'],'title':f['title'],'image':f.get('image'),'tier':d['tier'],
                             'year':d['year'],'collections':d['collections'],'research_plan':d['research_plan'],
                             'cover_type':f.get('cover_type'),'evidence_asset':False})
        except Exception:
            chapters.append({'id':f['id'],'title':f['title'],'image':f.get('image'),
                             'cover_type':f.get('cover_type'),'evidence_asset':False})
    return {'schema':'wne.visual-archive.story.v1','title':'Featured American History Evidence Board',
            'chapters':chapters,'count':len(chapters),'read_only':True}

@app.get('/api/updates')
def updates():
    notes=[]
    for p in sorted(ROOT.glob('RELEASE-NOTES*.md')):
        try:
            notes.append({'file':p.name,'content':p.read_text(encoding='utf-8',errors='ignore')[:4000]})
        except OSError:
            pass
    return {'version':app.version,'release_notes':notes,'port':18904,'health':'/health','capabilities':'/capabilities','read_only':True}

@app.get('/api/manifest/download')
def manifest_download():
    return {'schema':'wne.visual-archive.manifest.v1','app_id':'wne-visual-archive','version':app.version,
            'base_url':'http://127.0.0.1:18904','health_endpoint':'/health','capabilities_endpoint':'/capabilities',
            'featured_endpoint':'/api/featured','atlas_endpoint':'/api/atlas','incidents_endpoint':'/api/incidents','dossier_endpoint':'/api/dossiers/{event_id}',
            'export_endpoints':['/api/export/story-engine/{event_id}','/api/export/timeline/{event_id}','/api/export/dossier/{event_id}'],
            'read_only':True,'original_media_auto_download':False,'mission_control':'register manifest and manually start service'}

@app.get('/api/featured/{event_id}')
def featured_event(event_id:str):
    item=next((x for x in FEATURED_TOPICS if x['id']==event_id),None)
    if not item: raise HTTPException(404,'Unknown featured topic')
    event,config,groups=collection_config(event_id)
    return {'featured':dict(item,cover_type='illustrative_concept_art',evidence_asset=False,
                            image_label='Illustrative concept art — not archival evidence'),
            'event':{'id':event[0],'name':event[1],'year':event[2]},
            'collections':[{'id':g[0],'name':g[1]} for g in groups],'read_only':True}

@app.get('/api/dossiers/{event_id}')
def dossier(event_id:str):
    event,config,groups=collection_config(event_id)
    tier=_priority_tier(event_id)
    image=next((x['image'] for x in FEATURED_TOPICS if x['id']==event_id),None)
    return {'event_id':event_id,'name':event[1],'year':event[2],'tier':tier,'priority_tier':tier,
            'research_status':'catalog_scaffold','claim_status':'unassessed',
            'featured_image':image,'featured_image_is_evidence':False if image else None,
            'featured_image_label':'Illustrative concept art — not archival evidence' if image else None,
            'collections':[{'id':g[0],'name':g[1],'scope':g[2]} for g in groups],
            'research_plan':event_research_plan(event_id,groups[0][0]),
            'read_only':True,'original_media_auto_download':False}

@app.get('/api/integration/ping')
def integration_ping():
    with connect() as c:
        counts={t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('assets','candidates','events')}
    return {'status':'ok','app_id':'wne-visual-archive','version':app.version,
            'port':18904,'counts':counts,'featured_topics':len(FEATURED_TOPICS),
            'read_only':True,'original_media_auto_download':False}

@app.get('/api/export/story-engine/{event_id}')
@app.get('/api/export/timeline/{event_id}')
@app.get('/api/export/dossier/{event_id}')
def export_dossier(event_id:str):
    d=dossier(event_id)
    return {'schema':'wne.visual-archive.dossier.v1','exported_for':['story_engine','timeline','discovery','wiki'],
            'dossier':d,'read_only':True}

SOURCES = [
('National Archives Catalog','https://catalog.archives.gov/','Government records; photographs; audiovisual'),
('Library of Congress','https://www.loc.gov/','Historical photographs; films; newspapers'),
('FBI Vault','https://vault.fbi.gov/','Investigative documents and exhibits'),
('Naval History and Heritage Command','https://www.history.navy.mil/','Navy historical images'),
('DVIDS','https://www.dvidshub.net/','Defense imagery and video'),
('Sixth Floor Museum','https://www.jfk.org/','JFK eyewitness films and photography'),
('Portal to Texas History','https://texashistory.unt.edu/','Dallas regional and police archives'),
('Mary Ferrell Foundation','https://www.maryferrell.org/','Assassination research documents'),
('The King Center','https://thekingcenter.org/','MLK archive'),
('Schomburg Center','https://www.nypl.org/research/schomburg','Black history and Malcolm X'),
('National Library of Israel','https://www.nli.org.il/en','1940s regional history'),
('United Nations Digital Library','https://digitallibrary.un.org/','UN diplomatic records'),
('Imperial War Museums','https://www.iwm.org.uk/collections','British Mandate and war history'),
('British Pathé','https://www.britishpathe.com/','Historical newsreels; license required'),
('Internet Archive','https://archive.org/','Video; film; records; rights vary'),
('C-SPAN','https://www.c-span.org/','Hearings and broadcasts'),
('Wikimedia Commons','https://commons.wikimedia.org/','File-specific licenses'),
('AP Archive','https://www.aparchive.com/','Licensed news video'),
('Getty Images','https://www.gettyimages.com/','Licensed editorial media')]
ALLOWED = {'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp','.gif','.mp4','.mov','.mkv','.webm','.avi','.mp3','.wav','.flac','.m4a','.pdf'}
MAX_UPLOAD = 2 * 1024 * 1024 * 1024

def now(): return datetime.now(timezone.utc).isoformat()
def connect():
    # WAL needs POSIX shared memory, which a Docker bind mount on Windows cannot
    # provide. Fall back to a rollback journal there instead of failing to boot.
    c=sqlite3.connect(DB, timeout=30); c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA journal_mode=WAL')
    except sqlite3.OperationalError:
        try:
            c.execute('PRAGMA journal_mode=TRUNCATE')
        except sqlite3.OperationalError:
            pass
    return c

def init():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,name TEXT,year INTEGER,category TEXT);
        CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY,name TEXT UNIQUE,url TEXT,focus TEXT);
        CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY,event_id TEXT,filename TEXT,sha256 TEXT,media_type TEXT,mime TEXT,size INTEGER,width INTEGER,height INTEGER,duration REAL,source_name TEXT,source_url TEXT,creator TEXT,captured_at TEXT,rights TEXT DEFAULT 'unknown',license TEXT,verification TEXT DEFAULT 'unreviewed',description TEXT,latitude REAL,longitude REAL,bearing REAL,notes TEXT DEFAULT '',file_path TEXT,thumbnail TEXT,created_at TEXT,FOREIGN KEY(event_id) REFERENCES events(id));
        CREATE INDEX IF NOT EXISTS idx_assets_sha ON assets(sha256); CREATE INDEX IF NOT EXISTS idx_assets_event ON assets(event_id);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,asset_id TEXT,action TEXT,details TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY,event_id TEXT NOT NULL,title TEXT NOT NULL,source_name TEXT DEFAULT '',source_url TEXT NOT NULL,preview_url TEXT DEFAULT '',media_type TEXT DEFAULT 'image',creator TEXT DEFAULT '',captured_at TEXT DEFAULT '',rights TEXT DEFAULT 'unknown',license TEXT DEFAULT '',notes TEXT DEFAULT '',status TEXT DEFAULT 'discovered',created_at TEXT,approved_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_candidates_status ON candidates(status);
        CREATE TABLE IF NOT EXISTS local_index(id TEXT PRIMARY KEY,root TEXT,path TEXT UNIQUE,filename TEXT,media_type TEXT,size INTEGER,mtime REAL,created_at TEXT);
        CREATE TABLE IF NOT EXISTS articles(id TEXT PRIMARY KEY,event_id TEXT,source_url TEXT,canonical_url TEXT,title TEXT,author TEXT,publication TEXT,published_at TEXT,language TEXT DEFAULT 'en',translation_status TEXT DEFAULT 'none',text TEXT,text_hash TEXT UNIQUE,wayback_url TEXT,recovered INTEGER DEFAULT 0,extracted_at TEXT,rights_status TEXT DEFAULT 'unknown',authenticity_lane TEXT DEFAULT 'unverified');
        CREATE TABLE IF NOT EXISTS quotes(id TEXT PRIMARY KEY,article_id TEXT,event_id TEXT,speaker TEXT,text TEXT,locator TEXT,page_ref TEXT,timecode TEXT,language TEXT DEFAULT 'en');
        CREATE TABLE IF NOT EXISTS claims(id TEXT PRIMARY KEY,event_id TEXT,statement TEXT,status TEXT DEFAULT 'unassessed',origin_ref TEXT,confidence REAL DEFAULT 0.0,first_use_year INTEGER,last_use_year INTEGER);
        CREATE TABLE IF NOT EXISTS claim_sources(claim_id TEXT,article_id TEXT,quote_id TEXT,supports INTEGER DEFAULT 1);
        CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(title,text,author);
        CREATE VIRTUAL TABLE IF NOT EXISTS quotes_fts USING fts5(text,speaker);
        CREATE VIRTUAL TABLE IF NOT EXISTS claims_fts USING fts5(statement);''')
        c.executemany('INSERT OR IGNORE INTO events VALUES(?,?,?,?)',EVENTS)
        c.executemany('INSERT OR IGNORE INTO sources(name,url,focus) VALUES(?,?,?)',SOURCES)
init()

# Media derivative pipeline: local WebP derivatives, QC state, perceptual hashes.
mediapipe.ensure_schema(DB)
MEDIA = mediapipe.DerivativePipeline(DB, MEDIA_CACHE)

# Authenticity lanes are independent of acquisition approval and rights.
LANES = ('unverified', 'archive', 'recreation')
RECREATION_KINDS = ('reenactment','ai_generated','cgi','composite','illustration','simulation','other')
def init_authenticity():
    with connect() as c:
        for table in ('assets','candidates'):
            columns={r['name'] for r in c.execute(f'PRAGMA table_info({table})')}
            for col,ddl in (
                ('authenticity_lane',"TEXT NOT NULL DEFAULT 'unverified'"),
                ('recreation_kind',"TEXT NOT NULL DEFAULT ''"),
                ('authenticity_basis',"TEXT NOT NULL DEFAULT ''"),
                ('original_record_url',"TEXT NOT NULL DEFAULT ''"),
                ('authenticity_reviewer',"TEXT NOT NULL DEFAULT ''"),
                ('authenticity_reviewed_at',"TEXT NOT NULL DEFAULT ''")
            ):
                if col not in columns:c.execute(f'ALTER TABLE {table} ADD COLUMN {col} {ddl}')
init_authenticity()

def lane_check(lane,kind,basis):
    if lane not in LANES:raise HTTPException(400,'Unknown authenticity lane')
    if kind and kind not in RECREATION_KINDS:raise HTTPException(400,'Unknown recreation type')
    if lane=='archive' and not basis.strip():raise HTTPException(400,'Verified archive requires provenance evidence')
    if lane=='recreation' and not kind:raise HTTPException(400,'Recreation type required')
    if lane!='recreation' and kind:raise HTTPException(400,'Recreation type is only valid in recreation lane')

from pydantic import BaseModel as AuthBaseModel
class AuthenticityUpdate(AuthBaseModel):
    lane: Literal['unverified','archive','recreation']
    recreation_kind: str = ''
    basis: str = ''
    original_record_url: str = ''
    reviewer: str = ''

@app.patch('/api/authenticity/{collection}/{record_id}')
def set_authenticity(collection:str,record_id:str,change:AuthenticityUpdate):
    if collection not in ('assets','candidates'):raise HTTPException(404,'Unknown collection')
    lane_check(change.lane,change.recreation_kind,change.basis)
    if change.original_record_url and not valid_http_url(change.original_record_url):
        raise HTTPException(400,'Invalid original record URL')
    with connect() as c:
        row=c.execute(f'SELECT id FROM {collection} WHERE id=?',(record_id,)).fetchone()
        if not row:raise HTTPException(404,'Record not found')
        c.execute(f"""UPDATE {collection} SET authenticity_lane=?,recreation_kind=?,authenticity_basis=?,
          original_record_url=?,authenticity_reviewer=?,authenticity_reviewed_at=? WHERE id=?""",
          (change.lane,change.recreation_kind,change.basis,change.original_record_url,change.reviewer,now(),record_id))
        if collection=='assets':log(c,record_id,'authenticity_review',change.lane+' '+change.basis[:200])
    return {'id':record_id,'lane':change.lane,'original_downloads':0}

@app.get('/api/authenticity')
def authenticity(lane:str='',collection:str='all',q:str=''):
    if lane and lane not in LANES:raise HTTPException(400,'Unknown lane')
    if collection not in ('all','assets','candidates'):raise HTTPException(400,'Unknown collection')
    items=[]
    with connect() as c:
        for table in ('assets','candidates'):
            if collection!='all' and table!=collection:continue
            sql=f'SELECT * FROM {table} WHERE 1=1';args=[]
            if lane:sql+=' AND authenticity_lane=?';args.append(lane)
            if q:sql+=' AND (filename LIKE ? OR source_name LIKE ?)' if table=='assets' else sql+' AND (title LIKE ? OR source_name LIKE ?)'
            if q:args.extend([f'%{q}%',f'%{q}%'])
            for row in c.execute(sql+' ORDER BY created_at DESC LIMIT 500',args):
                x=dict(row);x['collection']=table
                x['display_title']=x.get('filename') or x.get('title')
                items.append(x)
    return {'items':items,'counts':{k:sum(x['authenticity_lane']==k for x in items) for k in LANES},
      'note':'Archive lane requires documented provenance; no automated authenticity certification.'}

def asset_row(c, asset_id):
    r=c.execute('SELECT * FROM assets WHERE id=?',(asset_id,)).fetchone()
    if not r: raise HTTPException(404,'Asset not found')
    return dict(r)

def log(c, asset_id, action, details=''):
    c.execute('INSERT INTO audit(asset_id,action,details,created_at) VALUES(?,?,?,?)',(asset_id,action,details,now()))

@app.get('/',response_class=HTMLResponse)
def home():
    html=(ROOT/'static'/'index.html').read_text(encoding='utf-8')
    return HTMLResponse(html,headers={'Cache-Control':'no-store, max-age=0','Pragma':'no-cache'})

@app.get('/api/archive-map')
def archive_map():
    # In Docker /app/data is a volume (no archive_map.json); the image ships a copy at /app/archive_map.json.
    for _p in (ROOT/'data'/'archive_map.json', ROOT/'archive_map.json'):
        if _p.is_file():
            data=json.loads(_p.read_text(encoding='utf-8')); break
    else:
        raise HTTPException(404, 'archive map data is not available')
    # Never return secrets; only expose whether expected environment variables are present.
    for k in data['api_keys']:
        k['configured']=bool(os.environ.get(k['env']))
    for src in data['sources']:
        env={'Europeana':'EUROPEANA_API_KEY','Smithsonian Open Access':'SMITHSONIAN_API_KEY'}.get(src['name'])
        if env: src['configured']=bool(os.environ.get(env))
    return data

@app.get('/api/events')
def events():
    with connect() as c:
        return [dict(r) for r in c.execute('SELECT e.*,COUNT(a.id) asset_count FROM events e LEFT JOIN assets a ON a.event_id=e.id GROUP BY e.id ORDER BY e.year,e.name')]

@app.get('/api/sources')
def sources():
    with connect() as c: return [dict(r) for r in c.execute('SELECT * FROM sources ORDER BY name')]

@app.get('/api/assets')
def assets(event_id:str='',media_type:str='',rights:str='',q:str='',limit:int=200,include_test:str=''):
    conditions=[]; vals=[]
    for field,val in [('event_id',event_id),('media_type',media_type),('rights',rights)]:
        if val: conditions.append(f'{field}=?');vals.append(val)
    if q: conditions.append('(filename LIKE ? OR description LIKE ? OR creator LIKE ? OR source_name LIKE ?)'); vals += [f'%{q}%']*4
    if not include_test:
        conditions.append("(source_name NOT LIKE '%Test only%' AND (source_url NOT LIKE '%example.org%' OR source_url IS NULL OR source_url=''))")
    sql='SELECT id,event_id,filename,sha256,media_type,mime,size,width,height,duration,source_name,source_url,creator,captured_at,rights,license,verification,description,latitude,longitude,bearing,notes,thumbnail,created_at FROM assets'
    if conditions: sql+=' WHERE '+' AND '.join(conditions)
    sql+=' ORDER BY created_at DESC LIMIT ?';vals.append(max(1,min(limit,1000)))
    with connect() as c: return [dict(r) for r in c.execute(sql,vals)]

@app.post('/api/assets/upload')
async def upload(file:UploadFile=File(...),event_id:str=Form(...),source_name:str=Form(''),source_url:str=Form(''),rights:str=Form('unknown'),creator:str=Form('')):
    ext=Path(file.filename or '').suffix.lower()
    if ext not in ALLOWED: raise HTTPException(400,'Unsupported extension')
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?',(event_id,)).fetchone(): raise HTTPException(400,'Unknown event')
    if source_url and urlparse(source_url).scheme not in ('https','http'): raise HTTPException(400,'Invalid source URL')
    tmp=ORIGINALS/(uuid.uuid4().hex+'.partial');h=hashlib.sha256();size=0
    try:
        with tmp.open('wb') as out:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>MAX_UPLOAD: raise HTTPException(413,'Upload exceeds 2 GB limit')
                h.update(chunk);out.write(chunk)
        if not size: raise HTTPException(400,'Empty upload')
        digest=h.hexdigest();target=ORIGINALS/(digest+ext)
        if not target.exists(): tmp.replace(target)
        else: tmp.unlink()
        media='image' if ext in {'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp','.gif'} else 'video' if ext in {'.mp4','.mov','.mkv','.webm','.avi'} else 'audio' if ext in {'.mp3','.wav','.flac','.m4a'} else 'document'
        width=height=None;duration=None;thumb=None
        if media=='image' and rights_allow_thumbnail(rights):
            try:
                with Image.open(target) as im:
                    width,height=im.size
                    im.thumbnail((640,480)); thumb_name=digest+'.jpg'; thumb_path=THUMBS/thumb_name
                    if not thumb_path.exists(): ImageOps.exif_transpose(im).convert('RGB').save(thumb_path,quality=82)
                    thumb='/api/thumb/'+thumb_name
            except Exception: pass
        elif media in ('video','audio') and shutil.which('ffprobe'):
            try:
                result=subprocess.run(['ffprobe','-v','quiet','-print_format','json','-show_format','-show_streams',str(target)],capture_output=True,text=True,timeout=20)
                info=json.loads(result.stdout);duration=float(info.get('format',{}).get('duration') or 0)
                for s in info.get('streams',[]):
                    if s.get('codec_type')=='video': width=s.get('width');height=s.get('height');break
            except Exception: pass
        aid=uuid.uuid4().hex
        with connect() as c:
            duplicate_count=c.execute('SELECT COUNT(*) FROM assets WHERE sha256=?',(digest,)).fetchone()[0]
            c.execute('''INSERT INTO assets(id,event_id,filename,sha256,media_type,mime,size,width,height,duration,source_name,source_url,creator,rights,file_path,thumbnail,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(aid,event_id,Path(file.filename or 'upload').name,digest,media,file.content_type or mimetypes.guess_type(target.name)[0],size,width,height,duration,source_name,source_url,creator,rights,str(target),thumb,now()))
            log(c,aid,'ingested',json.dumps({'duplicate_existing_records':duplicate_count}))
        return {'id':aid,'sha256':digest,'duplicate_existing_records':duplicate_count,'media_type':media}
    finally:
        if tmp.exists(): tmp.unlink()

@app.get('/api/assets/{asset_id}')
def detail(asset_id:str):
    with connect() as c:
        a=asset_row(c,asset_id)
        a.pop('file_path',None)
        a['duplicates']=[r['id'] for r in c.execute('SELECT id FROM assets WHERE sha256=? AND id<>?',(a['sha256'],asset_id))]
        a['audit']=[dict(r) for r in c.execute('SELECT action,details,created_at FROM audit WHERE asset_id=? ORDER BY id DESC LIMIT 50',(asset_id,))]
        return a

@app.patch('/api/assets/{asset_id}')
def update(asset_id:str, fields:dict):
    allowed={'source_name','source_url','creator','captured_at','rights','license','verification','description','latitude','longitude','bearing','notes','event_id'}
    vals={k:v for k,v in fields.items() if k in allowed}
    if not vals: raise HTTPException(400,'No editable fields')
    if 'rights' in vals and vals['rights'] not in ('unknown','public-domain','cc-by','cc-by-sa','permission','restricted'): raise HTTPException(400,'Invalid rights')
    if 'verification' in vals and vals['verification'] not in ('unreviewed','verified','disputed','reconstruction'): raise HTTPException(400,'Invalid verification')
    if 'source_url' in vals and vals['source_url'] and urlparse(vals['source_url']).scheme not in ('http','https'): raise HTTPException(400,'Invalid URL')
    with connect() as c:
        asset_row(c,asset_id)
        c.execute('UPDATE assets SET '+','.join(k+'=?' for k in vals)+' WHERE id=?',[*vals.values(),asset_id]);log(c,asset_id,'metadata_updated',json.dumps(vals))
    return {'ok':True}

@app.get('/api/thumb/{name}')
def thumbnail(name:str):
    if not re.fullmatch(r'[a-f0-9]{64}\.jpg',name): raise HTTPException(400,'Invalid name')
    p=THUMBS/name
    if not p.exists(): raise HTTPException(404)
    return FileResponse(p)

@app.get('/api/assets/{asset_id}/download')
def download(asset_id:str):
    with connect() as c: a=asset_row(c,asset_id);log(c,asset_id,'original_download','Local operator downloaded original')
    p=Path(a['file_path'])
    if not p.is_file() or not p.resolve().is_relative_to(ORIGINALS): raise HTTPException(404)
    return FileResponse(p,filename=a['filename'],media_type='application/octet-stream')

@app.get('/api/assets/{asset_id}/obsidian',response_class=PlainTextResponse)
def obsidian(asset_id:str):
    with connect() as c: a=asset_row(c,asset_id)
    def quote(v): return json.dumps(v if v is not None else '',ensure_ascii=False)
    fields=['id','event_id','filename','sha256','media_type','source_name','source_url','creator','captured_at','rights','license','verification','latitude','longitude','bearing']
    yaml='---\n'+'\n'.join(f'{k}: {quote(a[k])}' for k in fields)+'\ntags: [WNE, VisualEvidence]\n---\n'
    body=f"\n# {a['filename']}\n\n## Description\n{a['description'] or 'Not yet described'}\n\n## Research notes\n{a['notes'] or ''}\n\n## Original\nLocal file: `{a['file_path']}`\n\n## Citation\nSource: {a['source_name'] or 'Unknown'} — {a['source_url'] or 'No source URL recorded'}\n"
    return PlainTextResponse(yaml+body,headers={'Content-Disposition':f'attachment; filename="wne-{asset_id}.md"'})

@app.get('/api/stats')
def stats():
    with connect() as c:
        return {'events':c.execute('SELECT COUNT(*) FROM events').fetchone()[0], 'assets':c.execute('SELECT COUNT(*) FROM assets').fetchone()[0], 'video':c.execute("SELECT COUNT(*) FROM assets WHERE media_type='video'").fetchone()[0], 'images':c.execute("SELECT COUNT(*) FROM assets WHERE media_type='image'").fetchone()[0], 'sources':c.execute('SELECT COUNT(*) FROM sources').fetchone()[0]}


# v0.2 discovery metadata queue. No endpoint fetches remote original bytes.
from pydantic import BaseModel, Field
from typing import Literal
class CandidateInput(BaseModel):
    event_id: str
    title: str = Field(min_length=1,max_length=400)
    source_url: str
    source_name: str = ''
    preview_url: str = ''
    media_type: Literal['image','video','audio','document'] = 'image'
    creator: str = ''
    captured_at: str = ''
    rights: Literal['unknown','public-domain','cc-by','cc-by-sa','permission','restricted'] = 'unknown'
    license: str = ''
    notes: str = ''

def valid_http_url(value):
    u=urlparse(value)
    return u.scheme in ('https','http') and bool(u.netloc) and not u.username and not u.password

@app.get('/api/candidates')
def candidates(event_id:str='',status:str='',q:str='',include_test:str=''):
    sql='SELECT * FROM candidates WHERE 1=1';args=[]
    if event_id:sql+=' AND event_id=?';args.append(event_id)
    if status:sql+=' AND status=?';args.append(status)
    if q:sql+=' AND (title LIKE ? OR source_name LIKE ? OR notes LIKE ?)';args.extend([f'%{q}%']*3)
    if not include_test:
        sql+=" AND (source_url NOT LIKE '%example.org%' OR source_url IS NULL)"
    sql+=' ORDER BY created_at DESC LIMIT 1000'
    with connect() as c:return [dict(r) for r in c.execute(sql,args)]

@app.get('/api/search')
def unified_search(q:str='',limit:int=20):
    """One global search across events, assets, dossiers, candidates."""
    q=(q or '').strip()
    if len(q)<2:
        return {'query':q,'events':[],'assets':[],'candidates':[],'hint':'Type at least 2 characters. Try "JFK", "Liberty", "Malcolm".'}
    like=f'%{q}%'
    out={'query':q,'events':[],'assets':[],'candidates':[],'text':[],'cases':[],'nexus':[],'videos':[],'gallery':[]}
    with connect() as c:
        out['events']=[dict(r) for r in c.execute('SELECT id,name,year,category FROM events WHERE id LIKE ? OR name LIKE ? OR category LIKE ? LIMIT ?', (like,like,like,min(limit,50)))]
        out['assets']=[dict(r) for r in c.execute("SELECT id,event_id,filename,media_type,source_name FROM assets WHERE (filename LIKE ? OR description LIKE ? OR creator LIKE ? OR source_name LIKE ?) AND (source_name NOT LIKE '%Test only%') LIMIT ?", (like,like,like,like,min(limit,50)))]
        out['candidates']=[dict(r) for r in c.execute("SELECT id,event_id,title,source_name,status FROM candidates WHERE (title LIKE ? OR source_name LIKE ?) AND source_url NOT LIKE '%example.org%' LIMIT ?", (like,like,min(limit,50)))]
        try:
            for r in c.execute('SELECT id,event_id,title FROM articles WHERE title LIKE ? OR text LIKE ? LIMIT ?', (like,like,12)):
                out['text'].append({'id':r['id'],'kind':'article','title':r['title'],'event_id':r['event_id']})
            for r in c.execute('SELECT id,event_id,speaker,text FROM quotes WHERE text LIKE ? OR speaker LIKE ? LIMIT ?', (like,like,12)):
                out['text'].append({'id':r['id'],'kind':'quote','title':(r['speaker'] or 'Quote')+': '+(r['text'] or '')[:80],'event_id':r['event_id']})
        except Exception:
            pass
        try:
            out['cases']=[dict(r) for r in c.execute('SELECT id,event_id,name,years,status FROM case_records WHERE name LIKE ? OR years LIKE ? OR actors LIKE ? OR what_happened LIKE ? LIMIT ?', (like,like,like,like,8))]
            out['nexus']=[dict(r) for r in c.execute('SELECT id,name,year,region FROM nexus_events WHERE name LIKE ? LIMIT ?', (like,8))]
            out['videos']=[dict(r) for r in c.execute('SELECT id,title,event_id FROM videos WHERE title LIKE ? LIMIT ?', (like,5))]
        except sqlite3.Error:
            pass
    try:
        gl=_gallery_load(); gq=q.lower(); hits=[]
        for ev, items in gl.items():
            if not isinstance(items, list):
                continue
            meta=_gallery_meta(ev) or {'name': ev}
            for it in items:
                cap=(it.get('caption') or '')
                if gq in cap.lower():
                    hits.append({'event_id': ev, 'event_name': meta.get('name', ev), 'caption': cap, 'thumb': it.get('thumb'), 'full': it.get('full')})
                    if len(hits) >= 8:
                        break
            if len(hits) >= 8:
                break
        out['gallery']=hits
    except Exception:
        out['gallery']=[]
    return out

@app.post('/api/candidates')
def add_candidate(item:CandidateInput):
    if not valid_http_url(item.source_url) or (item.preview_url and not valid_http_url(item.preview_url)):
        raise HTTPException(400,'Invalid http(s) URL')
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?',(item.event_id,)).fetchone():raise HTTPException(400,'Unknown event')
        existing=c.execute('SELECT id FROM candidates WHERE event_id=? AND source_url=?',(item.event_id,item.source_url)).fetchone()
        if existing:return {'id':existing['id'],'existing':True}
        cid=uuid.uuid4().hex
        c.execute('''INSERT INTO candidates(id,event_id,title,source_name,source_url,preview_url,media_type,creator,captured_at,rights,license,notes,status,created_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(cid,item.event_id,item.title,item.source_name,item.source_url,item.preview_url,item.media_type,item.creator,item.captured_at,item.rights,item.license,item.notes,'discovered',now()))
    return {'id':cid,'existing':False}

class BatchDecision(BaseModel):
    ids: list[str] = Field(min_length=1,max_length=50)
    decision: Literal['approve','reject','reset']

@app.post('/api/candidates/decision')
def decide_candidates(batch:BatchDecision):
    ids=list(dict.fromkeys(batch.ids))
    if len(ids)>50:raise HTTPException(400,'Maximum 50 candidates per batch')
    status={'approve':'approved','reject':'rejected','reset':'discovered'}[batch.decision]
    with connect() as c:
        rows=c.execute('SELECT id FROM candidates WHERE id IN ('+','.join('?' for _ in ids)+')',ids).fetchall()
        if len(rows)!=len(ids):raise HTTPException(404,'Unknown candidate in selection')
        c.executemany('UPDATE candidates SET status=?,approved_at=? WHERE id=?',[(status,now() if status=='approved' else None,x) for x in ids])
    return {'updated':len(ids),'status':status,'remote_downloads_started':0}

@app.get('/api/candidates/manifest')
def candidate_manifest(status:str='approved'):
    with connect() as c:
        rows=[dict(r) for r in c.execute('SELECT * FROM candidates WHERE status=? ORDER BY created_at',(status,))]
    return {'status':status,'count':len(rows),'remote_downloads_started':0,'items':rows}

@app.get('/api/local-index')
def indexed_files(q:str='',media_type:str='',limit:int=300):
    sql='SELECT * FROM local_index WHERE 1=1';args=[]
    if q:sql+=' AND filename LIKE ?';args.append('%'+q+'%')
    if media_type:sql+=' AND media_type=?';args.append(media_type)
    sql+=' ORDER BY filename LIMIT ?';args.append(min(max(limit,1),1000))
    with connect() as c:return [dict(r) for r in c.execute(sql,args)]

class ScanRequest(BaseModel):
    root: str
    max_files: int = Field(default=5000,ge=1,le=50000)

@app.post('/api/local-index/scan')
def scan_local(req:ScanRequest):
    # Only operator-allowlisted roots. Never read contents, hash, or move files.
    allowed=[Path(x).expanduser().resolve() for x in os.environ.get('WNE_SCAN_ROOTS','').split(os.pathsep) if x.strip()]
    root=Path(req.root).expanduser().resolve()
    if not any(root==a or root.is_relative_to(a) for a in allowed):
        raise HTTPException(403,'Root is not allowlisted in WNE_SCAN_ROOTS')
    if not root.is_dir():raise HTTPException(400,'Directory not found')
    found=0;new=0
    with connect() as c:
        for base,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if not (Path(base)/d).is_symlink()]
            for name in files:
                ext=Path(name).suffix.lower()
                if ext not in ALLOWED:continue
                path=Path(base)/name
                if path.is_symlink():continue
                try:st=path.stat()
                except OSError:continue
                media='image' if ext in {'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp','.gif'} else 'video' if ext in {'.mp4','.mov','.mkv','.webm','.avi'} else 'audio' if ext in {'.mp3','.wav','.flac','.m4a'} else 'document'
                cur=c.execute('INSERT OR IGNORE INTO local_index(id,root,path,filename,media_type,size,mtime,created_at) VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,str(root),str(path),name,media,st.st_size,st.st_mtime,now()))
                new+=cur.rowcount;found+=1
                if found>=req.max_files:break
            if found>=req.max_files:break
    return {'indexed':found,'new':new,'limit_reached':found>=req.max_files,'originals_moved':0,'originals_modified':0}


# v0.3 live discovery: public catalog metadata only; no original-media acquisition.
from urllib.parse import urlencode

# Session-bounded catalog response cache avoids repeat network searches while preserving live refresh.
import time
from threading import Lock
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
_catalog_cache = {}
_catalog_cache_lock = Lock()
CATALOG_CACHE_SECONDS = 600
CATALOG_USER_AGENT = ('WNEVisualArchive/2.9 (local research catalog; metadata only; '
                      'contact: local operator) Mozilla/5.0 (Windows NT 10.0; Win64; x64)')

# Provider resilience. A host that times out or rate-limits is backed off instead of
# being retried immediately, so one slow archive cannot starve a whole parallel search.
PROVIDER_TIMEOUT = 20          # per attempt, seconds
PROVIDER_ATTEMPTS = 3          # attempts per request
PROVIDER_BACKOFF_BASE = 1.2    # seconds
PROVIDER_BACKOFF_CAP = 12.0    # seconds
PROVIDER_CIRCUIT_THRESHOLD = 4 # consecutive failures before the host is paused
PROVIDER_CIRCUIT_COOLDOWN = 90 # seconds a failing host is skipped

_host_state = {}
_host_lock = Lock()

class ProviderError(Exception):
    """Classified upstream failure so the UI can explain *why* a catalog returned nothing."""
    def __init__(self, kind, detail=''):
        super().__init__(f'{kind}: {detail}' if detail else kind)
        self.kind = kind
        self.detail = detail

def _host_of(url):
    try: return urlparse(url).netloc.lower()
    except ValueError: return 'unknown'

def _host_snapshot(host):
    with _host_lock:
        return dict(_host_state.get(host) or {})

def _host_record(host, ok, kind='', elapsed_ms=0):
    now_mono = time.monotonic()
    with _host_lock:
        s = _host_state.setdefault(host, {'failures': 0, 'paused_until': 0.0, 'successes': 0,
                                         'last_error': '', 'last_ok': None, 'last_latency_ms': 0})
        if ok:
            s['failures'] = 0; s['successes'] += 1; s['last_ok'] = now_mono
            s['last_latency_ms'] = elapsed_ms; s['last_error'] = ''
        else:
            s['failures'] += 1; s['last_error'] = kind
            if s['failures'] >= PROVIDER_CIRCUIT_THRESHOLD:
                s['paused_until'] = now_mono + PROVIDER_CIRCUIT_COOLDOWN
                s['failures'] = 0
        return dict(s)

def _host_paused(host):
    with _host_lock:
        s = _host_state.get(host) or {}
        return time.monotonic() < s.get('paused_until', 0)

def _classify(exc):
    if isinstance(exc, ssl.SSLCertVerificationError):
        # Common cause on managed Windows machines: an antivirus TLS-scanning proxy
        # (e.g. "AVG Web/Mail Shield") intermittently serves a chain whose
        # intermediate certificate is expired. Retryable; never bypass verification.
        return 'tls_verify'
    if isinstance(exc, ssl.SSLError):
        return 'tls_error'
    if isinstance(exc, HTTPError):
        if exc.code in (429, 503): return 'rate_limited'
        if exc.code in (401, 403): return 'blocked'
        if exc.code == 404: return 'not_found'
        return f'http_{exc.code}'
    if isinstance(exc, URLError):
        reason = getattr(exc, 'reason', exc)
        if isinstance(reason, ssl.SSLCertVerificationError): return 'tls_verify'
        if isinstance(reason, ssl.SSLError): return 'tls_error'
        if isinstance(reason, TimeoutError) or 'timed out' in str(reason).lower(): return 'timeout'
        if isinstance(reason, ConnectionResetError) or 'reset' in str(reason).lower(): return 'reset'
        return 'unreachable'
    if isinstance(exc, TimeoutError): return 'timeout'
    if isinstance(exc, json.JSONDecodeError): return 'bad_payload'
    return type(exc).__name__

# Verification always stays on. Operators running behind a TLS-inspecting proxy can
# pin a CA bundle explicitly rather than the app silently trusting everything.
_CA_BUNDLE = os.environ.get('WNE_CA_BUNDLE','').strip()
_SSL_CONTEXT = None
def _ssl_context():
    global _SSL_CONTEXT
    if _SSL_CONTEXT is None:
        _SSL_CONTEXT = ssl.create_default_context()
        if _CA_BUNDLE and Path(_CA_BUNDLE).is_file():
            try: _SSL_CONTEXT.load_verify_locations(_CA_BUNDLE)
            except OSError: pass
    return _SSL_CONTEXT

def fetch_catalog(url):
    """Fetch catalog metadata with cache, retry, backoff and per-host circuit breaking."""
    with _catalog_cache_lock:
        entry=_catalog_cache.get(url)
        if entry and time.monotonic()-entry[0]<CATALOG_CACHE_SECONDS:
            return json.loads(json.dumps(entry[1]))
    host=_host_of(url)
    if _host_paused(host):
        raise ProviderError('circuit_open', f'{host} paused after repeated failures')
    last_kind=''; last_detail=''
    for attempt in range(1, PROVIDER_ATTEMPTS+1):
        started=time.monotonic()
        try:
            req=Request(url,headers={'User-Agent':CATALOG_USER_AGENT,'Accept':'application/json'})
            with urlopen(req,timeout=PROVIDER_TIMEOUT,context=_ssl_context()) as response:
                if int(response.status)!=200: raise ValueError('Catalog unavailable')
                payload=json.loads(response.read(3_000_000).decode('utf-8'))
            _host_record(host, True, elapsed_ms=int((time.monotonic()-started)*1000))
            with _catalog_cache_lock:
                if len(_catalog_cache)>100: _catalog_cache.clear()
                _catalog_cache[url]=(time.monotonic(),payload)
            return payload
        except Exception as exc:
            last_kind=_classify(exc); last_detail=str(exc)[:180]
            if last_kind in ('bad_payload','not_found','circuit_open'):
                break
            # TLS verification failures are retried: an intercepting proxy often
            # serves a healthy chain on the next connection. Verification stays on.
            if attempt < PROVIDER_ATTEMPTS:
                delay=min(PROVIDER_BACKOFF_CAP, PROVIDER_BACKOFF_BASE*(2**(attempt-1)))
                time.sleep(delay + random.uniform(0, 0.4))
    _host_record(host, False, last_kind)
    raise ProviderError(last_kind or 'unknown', last_detail)

@app.get('/api/link-registry')
def link_registry():
    """Every archive URL the app can emit, with its verified health class."""
    sources=[]
    for sid,entry in (LINK_REGISTRY.get('sources') or {}).items():
        sources.append({'id':sid,'name':entry.get('name',sid),'url':entry.get('url'),
                        'search_url':entry.get('search_url'),'focus':entry.get('focus',''),
                        'mode':entry.get('mode','catalog_link'),'health':entry.get('health','unknown')})
    retired=[{'id':k,'url':v.get('url'),'status':v.get('status'),'reason':v.get('reason'),
              'replaced_by':v.get('replaced_by'),'wayback_available':bool(v.get('wayback_available'))}
             for k,v in (retired_sources() or {}).items()]
    counts={}
    for s in sources: counts[s['health']]=counts.get(s['health'],0)+1
    return {'schema':'wne.link-registry.v1','checked_at':LINK_REGISTRY.get('checked_at'),
            'sources':sources,'retired':retired,'health_counts':counts,
            'health_meaning':LINK_REGISTRY.get('health_meaning',{}),
            'note':'bot_blocked means the host refuses scripted agents but works in a normal browser. It is not a dead link.',
            'read_only':True}

@app.get('/api/qc/assess')
def qc_assess(path:str=''):
    """Assess image quality and properties."""
    if not path:
        return {'error':'path required'}
    try:
        from PIL import Image
        full = ROOT / path.lstrip('/')
        if not full.exists():
            full = Path(path)
        if not full.exists():
            return {'error':'file not found','path':path}
        img = Image.open(full)
        w,h = img.size
        score = min(100, (w*h)/50000)
        return {'path':path,'width':w,'height':h,'format':img.format,
                'quality_score':round(score,1),'aspect_ratio':round(w/h,3),
                'megapixels':round(w*h/1e6,2),'mode':img.mode}
    except Exception as e:
        return {'error':str(e)[:200]}

@app.get('/api/text/search')
def text_search(q:str='', limit:int=20, type:str='all'):
    """Full-text search across articles, quotes, claims."""
    if not q or len(q) < 2:
        return {'results':[],'note':'Enter at least 2 characters'}
    conn = connect()
    results = []
    try:
        if type in ('all','articles'):
            rows = conn.execute("SELECT a.* FROM articles a JOIN articles_fts f ON a.rowid=f.rowid WHERE articles_fts MATCH ? ORDER BY rank LIMIT ?", (q,limit)).fetchall()
            for r in rows:
                results.append({'type':'article','id':r['id'],'title':r['title'],'text':(r['text'] or '')[:300],'event_id':r['event_id'],'source_url':r['source_url']})
        if type in ('all','quotes'):
            rows = conn.execute("SELECT q.* FROM quotes q JOIN quotes_fts f ON q.rowid=f.rowid WHERE quotes_fts MATCH ? ORDER BY rank LIMIT ?", (q,limit)).fetchall()
            for r in rows:
                results.append({'type':'quote','id':r['id'],'speaker':r['speaker'],'text':r['text'],'event_id':r['event_id'],'article_id':r['article_id']})
        if type in ('all','claims'):
            rows = conn.execute("SELECT c.* FROM claims c JOIN claims_fts f ON c.rowid=f.rowid WHERE claims_fts MATCH ? ORDER BY rank LIMIT ?", (q,limit)).fetchall()
            for r in rows:
                results.append({'type':'claim','id':r['id'],'statement':r['statement'],'status':r['status'],'event_id':r['event_id'],'confidence':r['confidence']})
    except Exception as e:
        return {'results':[],'error':str(e)[:200]}
    finally:
        conn.close()
    return {'query':q,'results':results,'count':len(results),'types_searched':type}

@app.get('/api/text/stats')
def text_stats():
    conn = connect()
    try:
        a = conn.execute('SELECT COUNT(*) FROM articles').fetchone()[0]
        q = conn.execute('SELECT COUNT(*) FROM quotes').fetchone()[0]
        c = conn.execute('SELECT COUNT(*) FROM claims').fetchone()[0]
        return {'articles':a,'quotes':q,'claims':c,'total':a+q+c}
    finally:
        conn.close()


# ---- v3.0 text-layer ingestion: free public APIs only, no keys, no original downloads. ----
# Tables articles/quotes/claims (+ standalone FTS5 mirrors) are the shared contract also
# consumed by Article Intelligence: same schema, same dedupe rule (text_hash), same lanes.
TEXT_CONNECTORS = ('wikipedia', 'wikiquote', 'openalex', 'gdelt', 'internetarchive')
TEXT_CAP = 30000

def _norm_text(t):
    return ' '.join((t or '').split())

def _store_article(c, event_id, source_url, canonical_url, title, author, publication, published_at, language, text, rights_status, wayback_url=''):
    import hashlib as _hl
    text = _norm_text(text)[:TEXT_CAP]
    if len(text) < 40:
        return ('empty', None)
    digest = _hl.sha256(text.encode('utf-8')).hexdigest()
    row = c.execute('SELECT id FROM articles WHERE text_hash=?', (digest,)).fetchone()
    if row:
        return ('existing', row['id'])
    aid = uuid.uuid4().hex
    cur = c.execute('INSERT INTO articles(id,event_id,source_url,canonical_url,title,author,publication,published_at,language,text,text_hash,wayback_url,extracted_at,rights_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (aid, event_id, source_url or '', canonical_url or source_url or '', (title or 'Untitled')[:500], (author or '')[:300], (publication or '')[:300], (published_at or '')[:30], language or 'en', text, digest, wayback_url or '', now(), rights_status or 'unknown'))
    try:
        c.execute('INSERT INTO articles_fts(rowid,title,text,author) VALUES(?,?,?,?)', (cur.lastrowid, (title or '')[:500], text, (author or '')[:300]))
    except Exception:
        pass
    return ('ingested', aid)

def _store_quote(c, article_id, event_id, speaker, text, locator=''):
    text = _norm_text(text)
    if not 20 <= len(text) <= 2000:
        return ('empty', None)
    row = c.execute('SELECT id FROM quotes WHERE event_id=? AND text=?', (event_id, text)).fetchone()
    if row:
        return ('existing', row['id'])
    qid = uuid.uuid4().hex
    cur = c.execute('INSERT INTO quotes(id,article_id,event_id,speaker,text,locator) VALUES(?,?,?,?,?,?)',
        (qid, article_id or '', event_id, (speaker or '')[:300], text, (locator or '')[:500]))
    try:
        c.execute('INSERT INTO quotes_fts(rowid,text,speaker) VALUES(?,?,?)', (cur.lastrowid, text, (speaker or '')[:300]))
    except Exception:
        pass
    return ('ingested', qid)

def _ingest_wikipedia(c, event_id, titles, limit):
    from urllib.parse import quote as _q
    out = {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': [], 'items': []}
    for t in (titles or [])[:max(1, min(limit, 25))]:
        try:
            url = 'https://en.wikipedia.org/w/api.php?action=query&format=json&prop=extracts|info&explaintext=1&exsectionformat=plain&redirects=1&inprop=url&titles=' + _q(t)
            payload = fetch_catalog(url)
            pages = (payload.get('query') or {}).get('pages') or {}
            page = next(iter(pages.values()), {})
            if not page or 'missing' in page:
                out['empty'] += 1
                continue
            status, aid = _store_article(c, event_id, page.get('fullurl', ''), page.get('fullurl', ''), page.get('title', t), '', 'Wikipedia', '', 'en', page.get('extract', ''), 'cc-by-sa')
            out[status if status in out else 'empty'] += 1
            if aid:
                out['items'].append({'id': aid, 'kind': 'article', 'title': page.get('title', t)})
        except ProviderError as exc:
            out['errors'].append('wikipedia:' + t + ':' + exc.kind)
        except Exception as exc:
            out['errors'].append('wikipedia:' + t + ':' + type(exc).__name__)
    return out

def _ingest_wikiquote(c, event_id, titles, limit):
    from urllib.parse import quote as _q
    out = {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': [], 'items': []}
    for t in (titles or [])[:max(1, min(limit, 25))]:
        try:
            url = 'https://en.wikiquote.org/w/api.php?action=query&format=json&prop=extracts&explaintext=1&exsectionformat=plain&redirects=1&titles=' + _q(t)
            payload = fetch_catalog(url)
            pages = (payload.get('query') or {}).get('pages') or {}
            page = next(iter(pages.values()), {})
            if not page or 'missing' in page:
                out['empty'] += 1
                continue
            extract = page.get('extract') or ''
            status, aid = _store_article(c, event_id, 'https://en.wikiquote.org/wiki/' + _q(t.replace(' ', '_')), '', page.get('title', t), '', 'Wikiquote', '', 'en', extract, 'cc-by-sa')
            out[status if status in out else 'empty'] += 1
            if aid:
                out['items'].append({'id': aid, 'kind': 'article', 'title': page.get('title', t)})
            made = 0
            for line in extract.splitlines():
                if made >= 25:
                    break
                s = line.strip().lstrip('*#: ').strip()
                if len(s) < 25 or len(s) > 600 or s.startswith('=') or s.lower().startswith('http'):
                    continue
                st, qid = _store_quote(c, aid or '', event_id, page.get('title', t), s, 'Wikiquote:' + page.get('title', t))
                if st == 'ingested':
                    made += 1
                    out['ingested'] += 1
                    out['items'].append({'id': qid, 'kind': 'quote', 'title': s[:80]})
                elif st == 'existing':
                    out['existing'] += 1
        except ProviderError as exc:
            out['errors'].append('wikiquote:' + t + ':' + exc.kind)
        except Exception as exc:
            out['errors'].append('wikiquote:' + t + ':' + type(exc).__name__)
    return out

def _openalex_abstract(inv):
    try:
        pairs = []
        for word, pos in (inv or {}).items():
            for p in pos:
                pairs.append((p, word))
        pairs.sort()
        return ' '.join(w for _, w in pairs)
    except Exception:
        return ''

def _ingest_openalex(c, event_id, query, limit):
    from urllib.parse import quote as _q
    out = {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': [], 'items': []}
    try:
        url = 'https://api.openalex.org/works?search=' + _q(query) + '&per-page=' + str(max(1, min(limit, 25)))
        payload = fetch_catalog(url)
    except ProviderError as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['openalex:' + exc.kind], 'items': []}
    except Exception as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['openalex:' + type(exc).__name__], 'items': []}
    for w in (payload.get('results') or [])[:max(1, min(limit, 25))]:
        try:
            title = w.get('display_name') or 'Untitled'
            doi = w.get('doi') or ''
            src = doi or w.get('id') or ''
            authors = ', '.join(a.get('author', {}).get('display_name', '') for a in (w.get('authorships') or [])[:3] if a.get('author'))
            pub = ((w.get('primary_location') or {}).get('source') or {}).get('display_name', '') or 'OpenAlex'
            abstract = _openalex_abstract(w.get('abstract_inverted_index'))
            if len(abstract) < 40:
                abstract = title + '. ' + pub + ', ' + str(w.get('publication_year', '')) + '. Metadata record only; consult source for full text.'
            status, aid = _store_article(c, event_id, src, doi or src, title, authors, pub, str(w.get('publication_date', '') or ''), 'en', abstract, 'metadata-cc0')
            out[status if status in out else 'empty'] += 1
            if aid:
                out['items'].append({'id': aid, 'kind': 'article', 'title': title[:120]})
        except Exception as exc:
            out['errors'].append('openalex:item:' + type(exc).__name__)
    return out

def _ingest_gdelt(c, event_id, query, limit):
    from urllib.parse import quote as _q
    out = {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': [], 'items': []}
    try:
        url = 'https://api.gdeltproject.org/api/v2/doc/doc?query=' + _q(query) + '&mode=artlist&maxrecords=' + str(max(1, min(limit, 25))) + '&format=json&sort=datedesc'
        payload = fetch_catalog(url)
    except ProviderError as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['gdelt:' + exc.kind], 'items': []}
    except Exception as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['gdelt:' + type(exc).__name__], 'items': []}
    for a in (payload.get('articles') or [])[:max(1, min(limit, 25))]:
        try:
            title = a.get('title') or 'Untitled'
            url = a.get('url') or ''
            seen = a.get('seendate') or ''
            pub = a.get('domain') or 'GDELT'
            day = (seen[:4] + '-' + seen[4:6] + '-' + seen[6:8]) if len(seen) >= 8 and seen[:8].isdigit() else ''
            text = title + '. Reported by ' + pub + (' on ' + day if day else '') + '. Link-only lead; full text remains at the source URL and is not republished here.'
            status, aid = _store_article(c, event_id, url, url, title, '', pub, day, 'en', text, 'link-only')
            out[status if status in out else 'empty'] += 1
            if aid:
                out['items'].append({'id': aid, 'kind': 'article', 'title': title[:120]})
        except Exception as exc:
            out['errors'].append('gdelt:item:' + type(exc).__name__)
    return out

def _ingest_internetarchive(c, event_id, query, limit):
    from urllib.parse import quote as _q
    out = {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': [], 'items': []}
    try:
        url = 'https://archive.org/advancedsearch.php?q=' + _q(query) + '&fl[]=identifier,title,description,creator,year&rows=' + str(max(1, min(limit, 25))) + '&output=json'
        payload = fetch_catalog(url)
    except ProviderError as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['internetarchive:' + exc.kind], 'items': []}
    except Exception as exc:
        return {'ingested': 0, 'existing': 0, 'empty': 0, 'errors': ['internetarchive:' + type(exc).__name__], 'items': []}
    docs = ((payload.get('response') or {}).get('docs')) or []
    for d in docs[:max(1, min(limit, 25))]:
        try:
            ident = d.get('identifier') or ''
            if not ident:
                out['empty'] += 1
                continue
            title = d.get('title') or ident
            desc = d.get('description') or ''
            if isinstance(desc, list):
                desc = ' '.join(str(x) for x in desc)
            creator = d.get('creator') or ''
            if isinstance(creator, list):
                creator = ', '.join(str(x) for x in creator[:3])
            year = str(d.get('year') or '')
            url = 'https://archive.org/details/' + ident
            text = desc if len(_norm_text(desc)) >= 40 else (title + '. ' + creator + ' ' + year + '. Metadata record only; files remain at the Internet Archive and are fetched only with explicit approval.')
            status, aid = _store_article(c, event_id, url, url, title, creator, 'Internet Archive', year, 'en', text, 'metadata-only')
            out[status if status in out else 'empty'] += 1
            if aid:
                out['items'].append({'id': aid, 'kind': 'article', 'title': title[:120] if isinstance(title, str) else ident})
        except Exception as exc:
            out['errors'].append('internetarchive:item:' + type(exc).__name__)
    return out

class TextIngestRequest(BaseModel):
    event_id: str
    source: str
    query: str = ''
    titles: list[str] = Field(default_factory=list, max_length=25)
    limit: int = 10

@app.post('/api/text/ingest')
def text_ingest(req:TextIngestRequest):
    if req.source not in TEXT_CONNECTORS:
        raise HTTPException(400, 'Unknown source. Use: ' + ', '.join(TEXT_CONNECTORS))
    limit = max(1, min(req.limit, 25))
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?', (req.event_id,)).fetchone():
            raise HTTPException(400, 'Unknown event')
        if req.source in ('wikipedia', 'wikiquote'):
            if not req.titles:
                raise HTTPException(400, 'titles is required for ' + req.source)
            fn = _ingest_wikipedia if req.source == 'wikipedia' else _ingest_wikiquote
            result = fn(c, req.event_id, req.titles, limit)
        else:
            if not req.query.strip():
                raise HTTPException(400, 'query is required for ' + req.source)
            fn = {'openalex': _ingest_openalex, 'gdelt': _ingest_gdelt, 'internetarchive': _ingest_internetarchive}[req.source]
            result = fn(c, req.event_id, req.query.strip(), limit)
    result.update({'event_id': req.event_id, 'source': req.source, 'original_downloads': 0,
        'note': 'Text stored for search and analysis only; never republished. Rights and lanes tracked per record.'})
    return result

class ClaimInput(BaseModel):
    event_id: str
    statement: str = Field(min_length=10, max_length=2000)
    origin_ref: str = ''
    confidence: float = 0.0

@app.post('/api/text/claims')
def text_claim_add(item:ClaimInput):
    statement = _norm_text(item.statement)
    if len(statement) < 10:
        raise HTTPException(400, 'Statement too short')
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?', (item.event_id,)).fetchone():
            raise HTTPException(400, 'Unknown event')
        cid = uuid.uuid4().hex
        cur = c.execute('INSERT INTO claims(id,event_id,statement,status,origin_ref,confidence) VALUES(?,?,?,?,?,?)',
            (cid, item.event_id, statement, 'unassessed', (item.origin_ref or '')[:1000], max(0.0, min(1.0, item.confidence))))
        try:
            c.execute('INSERT INTO claims_fts(rowid,statement) VALUES(?,?)', (cur.lastrowid, statement))
        except Exception:
            pass
    return {'id': cid, 'status': 'unassessed', 'note': 'New claims start unassessed and require sourced review before any status change.'}

def _timeline_year(value):
    try:
        y = int(str(value or '')[:4])
        return y if 1000 <= y <= 2100 else None
    except (ValueError, TypeError):
        return None

@app.get('/api/phrase-timeline')
def phrase_timeline(phrase:str='', date_from:int=1800, date_to:int=2026, event_id:str=''):
    phrase = (phrase or '').strip().replace('"', '')
    if len(phrase) < 2:
        return {'phrase': phrase, 'buckets': [], 'total': 0, 'undated': 0, 'hits': [], 'hint': 'Enter at least 2 characters. Try "six million" with 1880-1945.'}
    date_from = max(1000, min(date_from, 2100)); date_to = max(1000, min(date_to, 2100))
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    match = '"' + phrase + '"'
    buckets = {}; undated = 0; hits = []
    with connect() as c:
        try:
            rows = c.execute('SELECT a.id,a.title,a.published_at,a.event_id,a.source_url FROM articles a JOIN articles_fts f ON a.rowid=f.rowid WHERE articles_fts MATCH ?' + (' AND a.event_id=?' if event_id else ''), ([match] + ([event_id] if event_id else []))).fetchall()
        except Exception:
            rows = []
        for r in rows:
            y = _timeline_year(r['published_at'])
            if y is None:
                undated += 1
            elif date_from <= y <= date_to:
                buckets[y] = buckets.get(y, 0) + 1
            if len(hits) < 50:
                hits.append({'id': r['id'], 'kind': 'article', 'title': r['title'], 'year': y, 'event_id': r['event_id'], 'source_url': r['source_url']})
        try:
            qrows = c.execute('SELECT q.id,q.text,q.speaker,q.event_id,a.published_at FROM quotes q LEFT JOIN articles a ON q.article_id=a.id JOIN quotes_fts f ON q.rowid=f.rowid WHERE quotes_fts MATCH ?' + (' AND q.event_id=?' if event_id else ''), ([match] + ([event_id] if event_id else []))).fetchall()
        except Exception:
            qrows = []
        for r in qrows:
            y = _timeline_year(r['published_at'])
            if y is None:
                undated += 1
            elif date_from <= y <= date_to:
                buckets[y] = buckets.get(y, 0) + 1
            if len(hits) < 50:
                hits.append({'id': r['id'], 'kind': 'quote', 'title': (r['speaker'] or 'Quote') + ': ' + (r['text'] or '')[:100], 'year': y, 'event_id': r['event_id'], 'source_url': ''})
    series = [{'year': y, 'count': buckets[y]} for y in sorted(buckets)]
    return {'phrase': phrase, 'from': date_from, 'to': date_to, 'event_id': event_id or None,
        'buckets': series, 'undated': undated, 'total': sum(buckets.values()), 'hits': hits,
        'note': 'Counts reflect the locally ingested corpus only. Every hit carries its source for verification.'}


# ---- Case records ------------------------------------------------------------
# Structured, searchable index of Israel-linked cases. Status separates what is
# documented from what is alleged, so a single status never overstates the
# evidence. Every row keeps its source for independent verification.
CASE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS case_records(
  id TEXT PRIMARY KEY, event_id TEXT, name TEXT, years TEXT, y0 INTEGER, y1 INTEGER,
  actors TEXT, what_happened TEXT, israel_connection TEXT, status TEXT,
  source TEXT, source_url TEXT, note TEXT, created_at TEXT)"""

def init_case_records():
    with connect() as con:
        con.executescript(CASE_TABLE_SQL)
init_case_records()

def _source_url(source):
    s = (source or '').strip()
    if not s:
        return ''
    if s.startswith('http'):
        return s
    if '.' in s and ' ' not in s:
        return 'https://' + s
    return ''

@app.get('/api/case-records')
def case_records(event_id:str='', status:str='', israel:str='', q:str='', limit:int=200):
    """Structured case index with filters on event, status, Israel connection and free text."""
    limit = max(1, min(limit, 500))
    sql = 'SELECT * FROM case_records WHERE 1=1'; args = []
    if event_id:
        sql += ' AND event_id=?'; args.append(event_id)
    if status:
        sql += ' AND status=?'; args.append(status)
    if israel:
        sql += ' AND israel_connection=?'; args.append(israel)
    if q:
        sql += ' AND (name LIKE ? OR actors LIKE ? OR what_happened LIKE ? OR note LIKE ?)'
        args.extend(['%' + q + '%'] * 4)
    sql += ' ORDER BY y0, name LIMIT ?'; args.append(limit)
    with connect() as con:
        rows = [dict(r) for r in con.execute(sql, args)]
        statuses = [r[0] for r in con.execute('SELECT DISTINCT status FROM case_records ORDER BY status')]
        israel_kinds = [r[0] for r in con.execute('SELECT DISTINCT israel_connection FROM case_records ORDER BY israel_connection')]
        totals = {r[0]: r[1] for r in con.execute('SELECT status, COUNT(*) FROM case_records GROUP BY status')}
    return {'records': rows, 'count': len(rows), 'statuses': statuses,
            'israel_connections': israel_kinds, 'status_totals': totals,
            'note': 'Status separates documented findings from allegations. Verify each record at its linked source.',
            'read_only': True}

# ---- Cross-service inbound routing -------------------------------------------
# Social Media Hunter / X Hunter / Montage Hunter post discovery leads here.
# Metadata only. Nothing is downloaded. Everything lands in the approval queue.
HUNTER_SOURCES = {
  'social-media-hunter': {'name':'Social Media Hunter','accepts':['image','video','document'],
      'note':'Social posts, threads and platform media. Expect low resolution and unknown rights.'},
  'x-hunter': {'name':'X Hunter','accepts':['image','video','document'],
      'note':'X/Twitter posts and linked media. Capture the canonical post URL, not the media CDN URL.'},
  'montage-hunter': {'name':'Montage Hunter','accepts':['video','image'],
      'note':'Video segments and keyframes. Include transcript excerpts and timecodes when known.'},
  'scout-director': {'name':'Scout Director','accepts':['image','video','audio','document'],
      'note':'Curated institutional leads found by the scouting engine.'},
  'article-intelligence': {'name':'Article Intelligence','accepts':['document'],
      'note':'Extracted articles and quotes. Use /api/text/ingest for full text instead.'},
}

class InboundLead(BaseModel):
    title: str = Field(min_length=1, max_length=400)
    source_url: str
    preview_url: str = ''
    media_type: Literal['image','video','audio','document'] = 'image'
    creator: str = ''
    captured_at: str = ''
    rights: Literal['unknown','public-domain','cc-by','cc-by-sa','permission','restricted'] = 'unknown'
    license: str = ''
    notes: str = ''
    duration_s: float | None = None
    transcript: str = ''

class InboundBatch(BaseModel):
    source: str
    event_id: str
    items: list[InboundLead] = Field(min_length=1, max_length=50)
    requester: str = ''

@app.get('/api/leads/routing')
def leads_routing():
    """Where each external collector should send what, and what we will not accept."""
    return {'schema':'wne.lead-routing.v1','endpoint':'POST /api/leads/inbound',
      'sources':{k:{**v,'event_ids':[e[0] for e in EVENTS]} for k,v in HUNTER_SOURCES.items()},
      'rules':{
        'metadata_only':'Originals are never downloaded by this endpoint. Preview URLs only.',
        'rights_must_be_stated':'Unknown rights stay unknown; they are never upgraded to public domain.',
        'batch_limit':50,
        'every_item_needs_source_url':'A canonical source record URL, not a CDN link, so the lead can be verified.',
        'event_id_required':'Leads without a WNE event id are rejected so nothing lands uncategorised.',
        'video_timecodes':'For video, supply duration_s and put timecodes in notes as HH:MM:SS.'},
      'read_only':True}

@app.post('/api/leads/inbound')
def leads_inbound(batch:InboundBatch):
    """Accept discovery leads from external collectors into the approval queue."""
    if batch.source not in HUNTER_SOURCES:
        raise HTTPException(400,'Unknown source. Use: '+', '.join(HUNTER_SOURCES))
    spec=HUNTER_SOURCES[batch.source]
    bad=[i.title for i in batch.items if i.media_type not in spec['accepts']]
    if bad:
        raise HTTPException(400,f"{batch.source} does not accept: {', '.join(sorted(set(bad)))}")
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?',(batch.event_id,)).fetchone():
            raise HTTPException(400,'Unknown event_id')
        saved=existing=0; rejected=0; ids=[]
        for item in batch.items:
            if not valid_http_url(item.source_url):
                rejected+=1; continue
            row=c.execute('SELECT id FROM candidates WHERE event_id=? AND source_url=?',(batch.event_id,item.source_url)).fetchone()
            if row:
                existing+=1; ids.append(row['id']); continue
            cid=uuid.uuid4().hex
            note=item.notes or ''
            if item.transcript:
                note=(note+' | transcript: '+item.transcript[:4000]).strip(' |')
            if item.duration_s is not None:
                note=(note+f" | duration: {item.duration_s:.1f}s").strip(' |')
            c.execute("INSERT INTO candidates(id,event_id,title,source_name,source_url,preview_url,media_type,creator,captured_at,rights,license,notes,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (cid,batch.event_id,item.title,batch.source,item.source_url,item.preview_url,
               item.media_type,item.creator,item.captured_at,item.rights,item.license,note,'discovered',now()))
            saved+=1; ids.append(cid)
    return {'source':batch.source,'event_id':batch.event_id,'saved':saved,'existing':existing,
      'rejected':rejected,'candidate_ids':ids,'original_downloads':0,
      'note':'Leads entered the review queue as metadata. Nothing was downloaded. Rights recorded as supplied.'}

@app.get('/api/events/{event_id}/segments')
def event_segments(event_id:str):
    """Collection segments for an event, with per-segment record counts."""
    event,config,groups=collection_config(event_id)
    out=[]
    with connect() as c:
        for gid,name,scope in groups:
            n=c.execute("SELECT COUNT(*) FROM collection_memberships m JOIN candidates cd ON cd.id=m.record_id WHERE m.record_type='candidates' AND m.collection_id=?",(gid,)).fetchone()[0]
            a=c.execute("SELECT COUNT(*) FROM collection_memberships m JOIN assets s ON s.id=m.record_id WHERE m.record_type='assets' AND m.collection_id=?",(gid,)).fetchone()[0]
            out.append({'id':gid,'name':name,'scope':scope,'candidates':n,'assets':a})
    return {'event_id':event_id,'event_name':event[1],'category':event[3],
      'segment_source':'override' if event_id in (config.get('overrides') or {}) else 'category',
      'segments':out,'count':len(out),'read_only':True}

# ---- Gallery: curated, deduplicated, quality-gated event galleries -----------
# Photos come from local archives (official originals) and from Discovery,
# cached to static/gallery/img so the browser never downloads a 138MP scan.
GALLERY_FILE = ROOT / 'static' / 'gallery' / 'gallery.json'
LOCAL_PICKS_FILE = ROOT / 'static' / 'gallery' / 'local_picks.json'

def _gallery_load():
    """Curated local picks plus crawled derivatives, merged and de-duplicated.

    Crawled rows are read from the derivative tables directly. The app's own
    MEDIA helper sets journal_mode=WAL, which needs a write lock the crawler
    may hold; that used to abort the merge and hide every crawled photo.
    """
    data = {}
    for path in (LOCAL_PICKS_FILE, GALLERY_FILE):
        try:
            part = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        for event, items in (part or {}).items():
            if not isinstance(items, list):
                continue
            bucket = data.setdefault(event, [])
            seen = {i.get('ahash') for i in bucket}
            for it in items:
                if not isinstance(it, dict) or not it.get('thumb'):
                    continue
                ah = it.get('ahash')
                if ah and ah in seen:
                    continue
                if ah:
                    seen.add(ah)
                it.setdefault('dims_note', 'original scan dimensions')
                bucket.append(it)

    crawled = 0
    try:
        con = sqlite3.connect(str(DB), timeout=20)
        con.row_factory = sqlite3.Row
        rows = con.execute("""SELECT id, collection, title, provider, source_url, rights, license,
                                     width, height, sharpness, phash, dhash, qc_state, gallery_score
                              FROM media_derivatives
                              WHERE status='ready' AND media_type='image'
                                AND qc_state IN ('pass','warn') AND collection IS NOT NULL
                                AND COALESCE(gallery_state,'')='pick'
                              ORDER BY collection, gallery_score DESC, sharpness DESC""").fetchall()
        files_by_id = {}
        if rows:
            for f in con.execute("""SELECT derivative_id, width, format FROM media_derivative_files
                                    WHERE derivative_id IN (%s)""" % ','.join('?' * len(rows)),
                                  [r['id'] for r in rows]).fetchall():
                files_by_id.setdefault(f['derivative_id'], []).append(
                    {'width': f['width'], 'format': f['format']})
        con.close()
    except Exception:
        rows = []

    for r in rows:
        try:
            event = (r['collection'] or '').split('/')[0]
            if not event:
                continue
            files = files_by_id.get(r['id']) or []
            if not files:
                continue
            thumb = next((f for f in files if f['width'] == 640), files[0])
            full = next((f for f in files if f['width'] == 1280), files[-1])
            bucket = data.setdefault(event, [])
            if any(i.get('source_url') == r['source_url'] for i in bucket):
                continue
            bucket.append({
                'id': r['id'],
                'caption': (r['title'] or 'Untitled')[:140],
                'why': "Catalog lead from %s. Verify provenance and rights at source." % (r['provider'] or 'a catalog'),
                'source_rel': '',
                'thumb': "/deriv/%s/%d.%s" % (r['id'], thumb['width'], thumb['format']),
                'full': "/deriv/%s/%d.%s" % (r['id'], full['width'], full['format']),
                'width': r['width'], 'height': r['height'],
                'megapixels': round((r['width'] or 0) * (r['height'] or 0) / 1e6, 2),
                'origin': 'discovery', 'rights': r['rights'] or 'unknown',
                'license': r['license'] or '',
                'source_name': r['provider'] or '',
                'source_url': r['source_url'] or '',
                'sharpness': r['sharpness'],
                'qc_state': r['qc_state'],
                'ahash': r['phash'] or '', 'dhash': r['dhash'] or '',
            })
            crawled += 1
        except Exception:
            continue
    data['__crawled__'] = crawled
    return data


def _gallery_meta(event_id):
    ev = next((e for e in EVENTS if e[0] == event_id), None)
    if not ev:
        return None
    return {'id': ev[0], 'name': ev[1], 'year': ev[2], 'category': ev[3]}

# ---- Case records ------------------------------------------------------------
# Structured, searchable index of Israel-linked cases. Status separates what is
# documented from what is alleged, so a single status never overstates the
# evidence. Every row keeps its source for independent verification.
CASE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS case_records(
  id TEXT PRIMARY KEY, event_id TEXT, name TEXT, years TEXT, y0 INTEGER, y1 INTEGER,
  actors TEXT, what_happened TEXT, israel_connection TEXT, status TEXT,
  source TEXT, source_url TEXT, note TEXT, created_at TEXT)"""

init_case_records()

@app.get('/api/case-records/{record_id}')
def case_record(record_id:str):
    with connect() as con:
        row = con.execute('SELECT * FROM case_records WHERE id=?', (record_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Unknown case record')
    d = dict(row)
    ev = next((e for e in EVENTS if e[0] == d.get('event_id')), None)
    d['event_name'] = ev[1] if ev else d.get('event_id')
    d['event_year'] = ev[2] if ev else None
    return d

@app.get('/api/gallery/events')
def gallery_events():
    """Events with a curated gallery, case records, or both - ordered by year."""
    data = _gallery_load()
    case_counts = {}
    try:
        with connect() as c:
            for r in c.execute('SELECT event_id, COUNT(*) FROM case_records GROUP BY event_id'):
                case_counts[r[0]] = r[1]
    except sqlite3.Error:
        pass
    event_ids = set(data) | set(case_counts)
    out = []
    for event_id in event_ids:
        items = data.get(event_id, [])
        meta = _gallery_meta(event_id)
        if not meta:
            continue
        out.append({**meta, 'photo_count': len(items),
                    'case_count': case_counts.get(event_id, 0),
                    'total_megapixels': round(sum(i.get('megapixels', 0) for i in items), 1),
                    'origins': sorted({i.get('origin', 'unknown') for i in items}) if items else []})
    out.sort(key=lambda x: (x.get('year') or 0, x['name']))
    return {'events': out, 'count': len(out),
            'note': 'Photographs are distinct, quality-gated and de-duplicated. Case records keep their own status and source.'}

@app.get('/api/gallery/search')
def gallery_search(q:str='', limit:int=40):
    """Search galleries by event, caption, person, place or moment."""
    q = (q or '').strip()
    if len(q) < 2:
        return {'query': q, 'results': [], 'hint': 'Type at least 2 characters.'}
    like = f'%{q}%'
    data = _gallery_load()
    results = []
    for event_id, items in data.items():
        meta = _gallery_meta(event_id)
        if not meta:
            continue
        if like.strip('%') in (meta['name'] + ' ' + meta['category']):
            results.append({'type': 'event', 'event_id': event_id, 'title': meta['name'],
                            'year': meta['year'], 'photo_count': len(items)})
        for it in items:
            cap = (it.get('caption') or '') + ' ' + (it.get('why') or '') + ' ' + (it.get('source_rel') or '')
            if like in cap:
                results.append({'type': 'photo', 'event_id': event_id, 'event_name': meta['name'],
                                'year': meta['year'], 'caption': it.get('caption'),
                                'thumb': it.get('thumb'), 'full': it.get('full'),
                                'width': it.get('width'), 'height': it.get('height')})
    try:
        with connect() as c:
            for r in c.execute("SELECT id,event_id,statement,status FROM claims WHERE statement LIKE ? LIMIT 20", (like,)):
                results.append({'type': 'claim', 'event_id': r['event_id'], 'id': r['id'],
                                'title': r['statement'], 'status': r['status']})
            for r in c.execute("SELECT id,event_id,title FROM articles WHERE title LIKE ? LIMIT 20", (like,)):
                results.append({'type': 'article', 'event_id': r['event_id'], 'id': r['id'],
                                'title': r['title']})
    except sqlite3.Error:
        pass
    return {'query': q, 'results': results[:limit], 'count': min(len(results), limit)}

@app.get('/api/gallery/{event_id}')
def gallery_event(event_id:str):
    """One event gallery with photographs, presentation order, articles and claims."""
    meta = _gallery_meta(event_id)
    if not meta:
        raise HTTPException(404, 'Unknown event')
    data = _gallery_load()
    photos = data.get(event_id, [])
    # presentation order: highest resolution first so the strongest frame opens the set
    present = sorted(photos, key=lambda i: -(i.get('megapixels') or 0))
    articles = []
    claims = []
    cases = []
    try:
        with connect() as c:
            for r in c.execute("SELECT id,title,source_url,publication,published_at FROM articles WHERE event_id=? ORDER BY rowid LIMIT 12", (event_id,)):
                articles.append(dict(r))
            for r in c.execute("SELECT id,statement,status,origin_ref,first_use_year,last_use_year FROM claims WHERE event_id=? ORDER BY rowid LIMIT 12", (event_id,)):
                claims.append(dict(r))
            for r in c.execute("SELECT id,name,years,actors,what_happened,israel_connection,status,source,source_url,note FROM case_records WHERE event_id=? ORDER BY y0,name", (event_id,)):
                cases.append(dict(r))
    except sqlite3.Error:
        pass
    for _p in photos:
        _p['cite_id'] = citemod.make_id('p', _p['id']) if _p.get('id') else citemod.make_id('lp', hashlib.sha1((_p.get('thumb') or '').encode()).hexdigest()[:12])
    for _a in articles:
        _a['cite_id'] = citemod.make_id('a', _a['id'])
    for _c in claims:
        _c['cite_id'] = citemod.make_id('c', _c['id'])
    for _cs in cases:
        _cs['cite_id'] = citemod.make_id('cr', _cs['id'])
    return {**meta, 'photos': photos, 'photo_count': len(photos),
            'present_order': [p.get('thumb') for p in present],
            'articles': articles, 'claims': claims, 'case_records': cases,
            'quality': {'min_megapixels': 1.2, 'min_long_edge': 1200,
                        'dedupe': 'average hash + difference hash, Hamming <= 6 / <= 8'},
            'read_only': True}


# ---- Gallery: curated, deduplicated, quality-gated event galleries -----------
# Photos come from local archives (official originals) and from Discovery,
# cached to static/gallery/img so the browser never downloads a 138MP scan.
GALLERY_FILE = ROOT / 'static' / 'gallery' / 'gallery.json'
LOCAL_PICKS_FILE = ROOT / 'static' / 'gallery' / 'local_picks.json'

# ---- Case records ------------------------------------------------------------
# Structured, searchable index of Israel-linked cases. Status separates what is
# documented from what is alleged, so a single status never overstates the
# evidence. Every row keeps its source for independent verification.
CASE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS case_records(
  id TEXT PRIMARY KEY, event_id TEXT, name TEXT, years TEXT, y0 INTEGER, y1 INTEGER,
  actors TEXT, what_happened TEXT, israel_connection TEXT, status TEXT,
  source TEXT, source_url TEXT, note TEXT, created_at TEXT)"""

init_case_records()

# ---- Nexus: the master research map (230 events, 93 nodes, 47 relationships) ----
# Imported from the WNE nexus workbook. Every event carries a status and an
# evidence tier so nothing reads as established when it is not.
# ---- Nexus research map ------------------------------------------------------
# The archive ships with its research map: 230 event leads, the people and
# entities around them, the documented connections, and the source claims.
# Events are leads, not findings. Every one carries a status and an evidence tier.
NEXUS_SEED_FILE = ROOT / 'nexus_seed.json'

NEXUS_SCHEMA = """CREATE TABLE IF NOT EXISTS nexus_events(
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
  flags TEXT, source TEXT);"""

# Workbook event name -> archive event id, where they are the same investigation.
NEXUS_NAME_TO_EVENT = {
    "JFK assassination": "jfk", "Warren Commission": "jfk", "Zapruder film / JFK evidence": "jfk",
    "MLK assassination": "mlk", "RFK assassination": "rfk", "RFK campaign / Israel policy": "rfk",
    "RFK–Feinberg FBI name check": "rfk",
    "Iran-Contra affair": "iran-contra", "Iran-Contra independent counsel": "iran-contra",
    "Iran-Contra international arms networks": "iran-contra",
    "NUMEC / Apollo uranium investigation": "numec",
    "JFK–Dimona / U.S.–Israel nuclear inspections conflict": "numec",
    "Jonathan Pollard espionage case": "pollard", "Rafi Eitan / LAKAM and Pollard": "pollard",
    "AIPAC classified-information cases": "aipac-franklin",
    "AIPAC formation and AZC transition": "aipac-campaign",
    "American Zionist Council FARA investigation": "aipac-campaign",
    "Aaron Weisberg / AIPAC predecessor funding": "aipac-campaign",
    "USS Liberty attack": "uss-liberty", "Meyer Lansky / Israel-related networks": "meyer-lansky",
    "Watergate": "watergate", "9/11 intelligence failures": "gwot",
    "9/11 international networks": "gwot", "Patriot Act": "gwot",
    "Post-9/11 warrantless surveillance": "gwot",
    "Church Committee": "mlk", "FBI surveillance of civil-rights groups": "mlk",
    "Operation Mongoose": "mlk", "Operation Northwoods": "gwot", "Operation Gladio": "numec",
    "Israeli military-technology transfer investigations": "israel-china",
    "Israeli nuclear ambiguity": "numec", "Samson Option": "numec",
    "Abraham Feinberg nuclear fundraising network": "numec",
    "Angleton–Israeli intelligence liaison": "numec",
    "CIA mail-intercept program / Mail Cover": "numec",
    "LAKAM economic-espionage network": "pollard",
    "Iran Air Flight 655": "americans-killed", "Iran Air 655": "americans-killed",
    "C.D. Jackson / U.S. Zionist media networks": "media-influence",
    "Tobacco industry deception": "media-influence",
    "Snowden disclosures": "government-influence", "Cambridge Analytica": "media-influence",
    "Epstein investigations": "government-influence",
    "Panama Papers": "government-influence", "Paradise Papers": "government-influence",
    "Israeli Aerospace Industries (IAI) founding": "israel-china",
    "Rostow family / Israel policy networks": "government-influence",
}


def _classify_evidence(label):
    """Map a source's evidence label onto the archive's status vocabulary.

    The label itself is never discarded - it is kept verbatim in the note.
    This only decides which bucket the record sits in.
    """
    t = (label or '').lower()
    if 'established case fact' in t or 'documented' in t or 'confirmed' in t:
        return 'Confirmed'
    if 'disputed' in t or 'alleged' in t or 'unproven' in t or 'attributed' in t and 'verify' in t:
        return 'Alleged / disputed'
    if 'dispute' in t or 'investigation history' in t or 'chronology' in t or 'presentation' in t:
        return 'Partly confirmed'
    return 'Partly confirmed'


def _nexus_slug(text):
    import re as _re
    return _re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')[:70]


def init_nexus():
    """Create the nexus tables and seed them once from the workbook export."""
    with connect() as con:
        con.executescript(NEXUS_SCHEMA)
        have = con.execute('SELECT COUNT(*) FROM nexus_events').fetchone()[0]
        if have:
            return
        try:
            seed = json.loads(NEXUS_SEED_FILE.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return
        for e in seed.get('events', []):
            wne = NEXUS_NAME_TO_EVENT.get(e.get('name'))
            if not wne:
                low = (e.get('name') or '').lower()
                for k, v in NEXUS_NAME_TO_EVENT.items():
                    if k.lower() in low or low in k.lower():
                        wne = v
                        break
            con.execute("""INSERT OR REPLACE INTO nexus_events
                (id,region,name,year,angle,status,evidence_tier,wne_event_id,slug,source)
                VALUES(?,?,?,?,?,?,?,?,?,'nexus-workbook')""",
                (e.get('id'), e.get('region'), e.get('name'), e.get('year'), e.get('angle'),
                 e.get('status'), e.get('evidence_tier'), wne, _nexus_slug(e.get('name'))))
        for n in seed.get('nodes', []):
            con.execute("""INSERT OR REPLACE INTO nexus_nodes
                (id,node_type,name,region,primary_event,role,source)
                VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                (n.get('id'), n.get('node_type'), n.get('name'), n.get('region'),
                 n.get('primary_event'), n.get('role')))
        for ed in seed.get('edges', []):
            con.execute("""INSERT OR REPLACE INTO nexus_edges
                (id,from_node,to_node,from_name,to_name,theme,rel_type,description,source)
                VALUES(?,?,?,?,?,?,?,?,'nexus-workbook')""",
                (ed.get('id'), ed.get('from_node'), ed.get('to_node'), ed.get('from_name'),
                 ed.get('to_name'), ed.get('theme'), ed.get('rel_type'), ed.get('description')))
        for cl in seed.get('claims', []):
            con.execute("""INSERT OR REPLACE INTO nexus_claims
                (id,source_name,subjects,proposition,evidence_label,source_url,origin)
                VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                (cl.get('id'), cl.get('source_name'), cl.get('subjects'), cl.get('proposition'),
                 cl.get('evidence_label'), cl.get('source_url')))
            row = con.execute('SELECT id FROM case_records WHERE name=? AND event_id=?',
                              ((cl.get('subjects') or '')[:180], (cl.get('event_id') or 'government-influence'))).fetchone()
            cid = row['id'] if row else uuid.uuid4().hex
            con.execute("""INSERT OR REPLACE INTO case_records
                (id,event_id,name,years,y0,y1,actors,what_happened,israel_connection,
                 status,source,source_url,note,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (cid, (cl.get('event_id') or 'government-influence'), (cl.get('subjects') or '')[:180], '', None, None,
                 cl.get('source_name'), (cl.get('proposition') or '').strip(), 'Israel linked',
                 _classify_evidence(cl.get('evidence_label')),
                 cl.get('source_name'), (cl.get('source_url') or '').strip(),
                 (cl.get('evidence_label') or '').strip()[:900], now()))
        for cs in seed.get('cases', []):
            row = con.execute('SELECT id FROM case_records WHERE name=? AND event_id=?',
                              (cs.get('name'), cs.get('event_id'))).fetchone()
            cid = row['id'] if row else uuid.uuid4().hex
            con.execute(
                'INSERT OR REPLACE INTO case_records'
                ' (id,event_id,name,years,y0,y1,actors,what_happened,israel_connection,'
                ' status,source,source_url,note,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (cid, cs.get('event_id'), cs.get('name'), cs.get('years'), cs.get('y0'),
                 cs.get('y1'), cs.get('actors'), cs.get('what'), cs.get('israel'),
                 cs.get('status'), cs.get('source'), '', cs.get('note') or '', now()))
        for t in seed.get('tracker', []):
            con.execute("""INSERT OR REPLACE INTO nexus_tracker
                (event_key,event_id,region,name,year,flags,source)
                VALUES(?,?,?,?,?,?,'nexus-workbook')""",
                (t.get('event_key'), t.get('event_id'), t.get('region'), t.get('name'),
                 t.get('year'), json.dumps(t.get('flags') or {}, ensure_ascii=False)))

init_nexus()

@app.get('/api/nexus/summary')
def nexus_summary():
    with connect() as c:
        events = c.execute('SELECT COUNT(*) FROM nexus_events').fetchone()[0]
        mapped = c.execute('SELECT COUNT(*) FROM nexus_events WHERE wne_event_id IS NOT NULL').fetchone()[0]
        nodes = c.execute('SELECT COUNT(*) FROM nexus_nodes').fetchone()[0]
        edges = c.execute('SELECT COUNT(*) FROM nexus_edges').fetchone()[0]
        claims = c.execute('SELECT COUNT(*) FROM nexus_claims').fetchone()[0]
        tracker = c.execute('SELECT COUNT(*) FROM nexus_tracker').fetchone()[0]
        regions = {r[0]: r[1] for r in c.execute('SELECT region, COUNT(*) FROM nexus_events GROUP BY region')}
        years = c.execute('SELECT MIN(year), MAX(year) FROM nexus_events').fetchone()
        tiers = {r[0]: r[1] for r in c.execute('SELECT evidence_tier, COUNT(*) FROM nexus_events GROUP BY evidence_tier')}
        # how much of the research tracker has any record found at all
        found = 0
        for r in c.execute('SELECT flags FROM nexus_tracker'):
            try:
                f = json.loads(r[0] or '{}')
            except Exception:
                f = {}
            if any(str(v).strip() not in ('', '0') for v in f.values()):
                found += 1
    return {'events': events, 'events_mapped_to_archive': mapped, 'nodes': nodes,
            'relationships': edges, 'source_claims': claims, 'tracker_rows': tracker,
            'regions': regions, 'year_span': [years[0], years[1]], 'evidence_tiers': tiers,
            'tracker_rows_with_a_record': found,
            'note': 'Events are research leads requiring evidence review. Nothing here is a finding.',
            'read_only': True}

@app.get('/api/nexus/events')
def nexus_events(region:str='', q:str='', mapped:str='', limit:int=400):
    limit = max(1, min(limit, 600))
    sql = 'SELECT * FROM nexus_events WHERE 1=1'; args = []
    if region:
        sql += ' AND region=?'; args.append(region)
    if mapped == 'yes':
        sql += ' AND wne_event_id IS NOT NULL'
    if mapped == 'no':
        sql += ' AND wne_event_id IS NULL'
    if q:
        sql += ' AND (name LIKE ? OR angle LIKE ? OR region LIKE ?)'; args += ['%' + q + '%'] * 3
    sql += ' ORDER BY year, name LIMIT ?'; args.append(limit)
    with connect() as c:
        c.row_factory = sqlite3.Row
        rows = [dict(r) for r in c.execute(sql, args)]
    return {'events': rows, 'count': len(rows), 'read_only': True}

@app.get('/api/nexus/graph')
def nexus_graph(event:str='', limit:int=120):
    """Nodes and relationship edges, optionally centred on one event or theme."""
    limit = max(1, min(limit, 400))
    with connect() as c:
        c.row_factory = sqlite3.Row
        if event:
            nodes = [dict(r) for r in c.execute(
                'SELECT * FROM nexus_nodes WHERE primary_event LIKE ? OR name LIKE ?',
                ('%' + event + '%', '%' + event + '%'))]
            names = {n['name'] for n in nodes}
            edges = [dict(r) for r in c.execute(
                'SELECT * FROM nexus_edges WHERE from_name IN (%s) OR to_name IN (%s) OR theme LIKE ?'
                % ','.join('?' * len(names)), (*names, *names, '%' + event + '%'))] if names else []
        else:
            nodes = [dict(r) for r in c.execute('SELECT * FROM nexus_nodes LIMIT ?', (limit,))]
            edges = [dict(r) for r in c.execute('SELECT * FROM nexus_edges LIMIT ?', (limit,))]
    return {'nodes': nodes, 'edges': edges, 'node_count': len(nodes), 'edge_count': len(edges),
            'note': 'An edge means a research connection, not a proven link. Each edge carries its own description.',
            'read_only': True}

@app.get('/api/nexus/claims')
def nexus_claims():
    with connect() as c:
        c.row_factory = sqlite3.Row
        rows = [dict(r) for r in c.execute('SELECT * FROM nexus_claims ORDER BY id')]
    return {'claims': rows, 'count': len(rows),
            'note': 'Each claim names its source and an evidence label. Verify the primary record before relying on it.',
            'read_only': True}

@app.get('/api/nexus/tracker')
def nexus_tracker(limit:int=300):
    limit = max(1, min(limit, 400))
    with connect() as c:
        c.row_factory = sqlite3.Row
        rows = []
        for r in c.execute('SELECT * FROM nexus_tracker LIMIT ?', (limit,)):
            d = dict(r)
            try:
                d['flags'] = json.loads(d.get('flags') or '{}')
            except Exception:
                d['flags'] = {}
            rows.append(d)
    return {'rows': rows, 'count': len(rows),
            'note': 'Which classes of record exist for each event. Zero means nothing has been located yet.',
            'read_only': True}

@app.get('/api/qc/variants')
def qc_variants():
    """List display variants."""
    d = ROOT / 'data' / 'display_variants'
    if not d.exists():
        return {'variants':[],'count':0}
    files = sorted(d.glob('*'))
    return {'variants':[{'name':f.name,'size':f.stat().st_size,'path':str(f.relative_to(ROOT))} for f in files[:100]],
            'count':len(files)}

@app.get('/api/wayback/recover')
def wayback_recover(url:str, limit:int=5):
    """Find archived snapshots of a URL via Wayback CDX API."""
    import urllib.parse
    if not url.startswith('http'):
        raise HTTPException(400, 'url must start with http')
    encoded = urllib.parse.quote(url, safe='')
    cdx = f'https://web.archive.org/cdx/search/cdx?url={encoded}&output=json&limit={limit}&filter=statuscode:200&sort=reverse'
    try:
        payload = fetch_catalog(cdx)
        if not payload or len(payload) < 2:
            return {'url':url,'snapshots':[],'note':'No snapshots found'}
        headers = payload[0]
        rows = payload[1:]
        snaps = []
        for row in rows:
            rec = dict(zip(headers, row))
            snap = rec.get('timestamp','')
            if snap:
                snaps.append({'timestamp':snap,'url':f"https://web.archive.org/web/{snap}/{url}",
                             'status':rec.get('statuscode',''),'length':rec.get('length','')})
        return {'url':url,'snapshots':snaps,'count':len(snaps),'note':'Snapshots from Internet Archive Wayback Machine'}
    except Exception as e:
        return {'url':url,'snapshots':[],'error':str(e)[:200]}

@app.get('/api/events/{event_id}/sources')
def event_sources_list(event_id:str):
    """Per-event specialist routing with health and search templates."""
    if event_id not in {e[0] for e in EVENTS}: raise HTTPException(404,'Unknown event')
    items=_event_priority_sources(event_id)
    return {'event_id':event_id,'sources':items,'count':len(items),
            'note':'Research destinations, not verified holdings or live integrations.',
            'original_downloads':0,'read_only':True}

@app.get('/api/providers/health')
def provider_health():
    """Per-host reliability so a partial search is explained rather than silently thin."""
    hosts=[]
    with _host_lock:
        items=list(_host_state.items())
    for host,s in items:
        hosts.append({'host':host,'successes':s.get('successes',0),'consecutive_failures':s.get('failures',0),
                      'last_error':s.get('last_error',''),'last_latency_ms':s.get('last_latency_ms',0),
                      'paused':time.monotonic()<s.get('paused_until',0),
                      'cooldown_remaining_s':max(0,int(s.get('paused_until',0)-time.monotonic())) if s.get('paused_until') else 0})
    hosts.sort(key=lambda x:-x['successes'])
    configured=[{'id':pid,'name':name,'mode':mode} for pid,name,mode,_ in CATALOGS]
    live_ids=['loc','commons','internetarchive']
    return {'hosts':hosts,'timeout_s':PROVIDER_TIMEOUT,'attempts':PROVIDER_ATTEMPTS,
            'circuit_threshold':PROVIDER_CIRCUIT_THRESHOLD,'circuit_cooldown_s':PROVIDER_CIRCUIT_COOLDOWN,
            'cache_ttl_s':CATALOG_CACHE_SECONDS,'read_only':True,
            'configured_catalogs':configured,'live_catalog_ids':live_ids,
            'note':'hosts fills after Discovery runs; configured_catalogs is always available.'}

def safe_catalog_link(url):
    return url if isinstance(url,str) and valid_http_url(url) else ''

# Catalog integrations: APIs are queried for metadata and preview URLs only.
# Institutions without a documented unauthenticated public image-search API are
# exposed as direct-search links, never silently scraped or counted as live APIs.
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote
CATALOGS = [
 ('aic','Art Institute of Chicago','api',registry_url('aic','https://www.artic.edu/')),
 ('cleveland','Cleveland Museum of Art','api',registry_url('cleveland','https://www.clevelandart.org/')),
 ('loc','Library of Congress','api',registry_url('loc','https://www.loc.gov/')),
 ('locpictures','LOC Prints & Photographs','api',registry_url('loc-pictures','https://www.loc.gov/pictures/')),
 ('commons','Wikimedia Commons','api',registry_url('commons','https://commons.wikimedia.org/')),
 ('openverse','Openverse (Creative Commons)','api','https://openverse.org/'),
 ('flickr','Flickr public feed','api','https://www.flickr.com/'),
 ('europeana','Europeana','key-required',registry_url('europeana','https://www.europeana.eu/en/search')),
 ('smithsonian','Smithsonian Open Access','key-required',registry_url('smithsonian','https://www.si.edu/openaccess')),
 ('nypl','NYPL Digital Collections','catalog-link',registry_url('nypl','https://digitalcollections.nypl.org/')),
 ('internetarchive','Internet Archive','api',registry_url('internetarchive','https://archive.org/')),
 ('nara','U.S. National Archives','catalog-link',registry_url('nara-catalog','https://catalog.archives.gov/')),
 ('fbi','FBI Vault','catalog-link',registry_url('fbi-vault','https://vault.fbi.gov/')),
 ('navy','Naval History and Heritage Command','catalog-link',registry_url('navy','https://www.history.navy.mil/')),
 ('dvids','DVIDS','catalog-link',registry_url('dvids','https://www.dvidshub.net/')),
 ('sixthfloor','Sixth Floor Museum','catalog-link',registry_url('sixth-floor','https://www.jfk.org/?s=')),
 ('texas','Portal to Texas History','catalog-link',registry_url('portal-texas','https://texashistory.unt.edu/explore/collections/jfkdp/')),
 ('ferrell','Mary Ferrell Foundation','catalog-link',registry_url('ferrell','https://www.maryferrell.org/')),
 ('king','The King Center','catalog-link',registry_url('king-center','https://thekingcenter.org/')),
 ('schomburg','Schomburg Center','catalog-link',registry_url('schomburg','https://www.nypl.org/research/schomburg')),
 ('nli','National Library of Israel','catalog-link',registry_url('nli','https://www.nli.org.il/en')),
 ('un','United Nations Digital Library','catalog-link',registry_url('un-library','https://digitallibrary.un.org/')),
 ('iwm','Imperial War Museums','catalog-link',registry_url('iwm','https://www.iwm.org.uk/collections')),
 ('pathe','British Pathé','catalog-link',registry_url('pathe','https://www.britishpathe.com/')),
 ('cspan','C-SPAN','catalog-link',registry_url('cspan','https://www.c-span.org/')),
 ('ap','AP Archive','catalog-link',registry_url('ap-archive','https://www.aparchive.com/')),
 ('getty','Getty Images','catalog-link',registry_url('getty','https://www.gettyimages.com/')),
]
CATALOG_BY_ID={x[0]:x for x in CATALOGS}
LIVE_PROVIDERS=('loc','locpictures','commons','openverse','flickr','internetarchive','aic','cleveland')
SMART_PROVIDERS=('loc','locpictures','commons','internetarchive','openverse')
SEARCH_LINKS={
 'nypl':registry_search_url('nypl','https://digitalcollections.nypl.org/search/index?keywords='),
 'nara':registry_search_url('nara-catalog','https://catalog.archives.gov/search?q='),
 'fbi':registry_search_url('fbi-vault','https://vault.fbi.gov/search?SearchableText='),
 'navy':registry_search_url('navy','https://www.history.navy.mil/search.html?q='),
 'dvids':registry_search_url('dvids','https://www.dvidshub.net/search?q='),
 'texas':registry_search_url('portal-texas','https://texashistory.unt.edu/search/?q='),
 'ferrell':registry_search_url('ferrell','https://www.maryferrell.org/search/?q='),
 'nli':registry_search_url('nli','https://www.nli.org.il/en/search?query='),
 'un':registry_search_url('un-library','https://digitallibrary.un.org/search?ln=en&p='),
 'iwm':registry_search_url('iwm','https://www.iwm.org.uk/collections/search?query='),
 'pathe':registry_search_url('pathe','https://www.britishpathe.com/search/?searchQuery='),
 'cspan':registry_search_url('cspan','https://www.c-span.org/search/?searchtype=Videos&query='),
 'getty':registry_search_url('getty','https://www.gettyimages.com/photos/'),
 'ap':registry_search_url('ap-archive','https://www.aparchive.com/search?query='),
 'schomburg':registry_search_url('schomburg','https://digitalcollections.nypl.org/search/index?keywords='),
 'king':registry_search_url('king-center','https://wwwkingcenter.org/?s='),
 'sixthfloor':registry_search_url('sixth-floor','https://www.jfk.org/?s='),
 'europeana':registry_search_url('europeana','https://www.europeana.eu/en/search?query='),
 'smithsonian':registry_search_url('smithsonian','https://www.si.edu/es/search/collection-images?edan_q='),
}
SEARCH_LINKS['king']=registry_search_url('king-center','https://thekingcenter.org/?s=')
@app.get('/api/discover/providers')
def discovery_providers():
    out=[]
    for i,n,mode,url in CATALOGS:
        if i in LIVE_PROVIDERS:
            active,configured=True,True
        elif mode=='key-required':
            env='EUROPEANA_API_KEY' if i=='europeana' else 'SMITHSONIAN_API_KEY'
            configured=bool(os.environ.get(env))
            active=configured or i=='smithsonian'   # Smithsonian falls back to the rate-limited DEMO_KEY
        else:
            active,configured=False,False
        out.append({'id':i,'name':n,'mode':mode,'url':url,'active':active,'configured':configured})
    return out

def _entry(provider,ident,title,source,preview='',date='',creator='',license='',media='image'):
    source=safe_catalog_link(source); preview=safe_catalog_link(preview)
    if not source:return None
    return {'id':provider+':'+str(ident),'provider':CATALOG_BY_ID[provider][1], 'title':str(title or 'Untitled')[:400],
      'source_url':source,'preview_url':preview,'media_type':media,'creator':str(creator or '')[:250],
      'captured_at':str(date or '')[:80], 'rights':'unknown','license':str(license or '')[:400],
      'notes':'Catalog lead only. Verify identity, date, context, rights and source before use.'}

def search_provider(pid,q,limit,page,event_id=''):
    out=[];more=False
    if pid=='openverse':
        out,more=connmod.search_openverse(q,limit,page)
    elif pid=='flickr':
        out,more=connmod.search_flickr(q,limit,page)
    elif pid=='locpictures':
        out,more=connmod.search_locpictures(q,limit,page)
    elif pid=='aic':
        params={'q':q,'page':page,'limit':limit,'fields':'id,title,date_display,artist_display,image_id,is_public_domain,thumbnail'}
        data=fetch_catalog('https://api.artic.edu/api/v1/artworks/search?'+urlencode(params))
        pg=data.get('pagination') or {};more=int(pg.get('total',0) or 0)>page*limit
        for it in data.get('data',[]):
            ident=it.get('id');img=it.get('image_id')
            preview='https://www.artic.edu/iiif/2/'+quote(img,safe='')+'/full/1000,/0/default.jpg' if img else ''
            out.append(_entry(pid,ident,it.get('title'),'https://www.artic.edu/artworks/'+str(ident),preview,it.get('date_display'),it.get('artist_display'),'Public domain' if it.get('is_public_domain') else 'Check museum rights'))
    elif pid=='cleveland':
        data=fetch_catalog('https://openaccess-api.clevelandart.org/api/artworks/?'+urlencode({'q':q,'limit':limit,'skip':(page-1)*limit,'has_image':1}))
        more=int(data.get('info',{}).get('total',0) or 0)>page*limit
        for it in data.get('data',[]):
            imgs=it.get('images') or {};thumb=(imgs.get('web') or imgs.get('print') or {}).get('url','')
            out.append(_entry(pid,it.get('id'),it.get('title'),it.get('url') or 'https://www.clevelandart.org/art/'+str(it.get('accession_number','')),thumb,it.get('creation_date'),', '.join(str(x.get('name','')) for x in it.get('creators',[]) if isinstance(x,dict)), 'CC0' if it.get('share_license_status')=='CC0' else 'Check museum rights'))
    elif pid=='loc':
        out,more=connmod.search_loc(q,limit,page)
    elif pid=='commons':
        out,more=connmod.search_commons(q,limit,page,event_id)
    elif pid=='internetarchive':
        query='('+q+') AND mediatype:(image OR movies)'
        params={'q':query,'fl[]':['identifier','title','date','creator','mediatype'],'rows':limit,'page':page,'output':'json'}
        data=fetch_catalog('https://archive.org/advancedsearch.php?'+urlencode(params,doseq=True))
        response=data.get('response',{});more=int(response.get('numFound',0))>page*limit
        for it in response.get('docs',[]):
            ident=it.get('identifier','');out.append(_entry(pid,ident,it.get('title'), 'https://archive.org/details/'+quote(ident,safe=''), 'https://archive.org/services/img/'+quote(ident,safe=''),it.get('date'),it.get('creator'),media='video' if it.get('mediatype')=='movies' else 'image'))
    elif pid=='nypl':
        # NYPL public API requires an API token for its item metadata endpoint.
        # Keep it a search link until an authorized API key is configured.
        raise ValueError('NYPL API credentials required; use catalog link')
    elif pid=='europeana':
        key=os.environ.get('EUROPEANA_API_KEY','')
        if not key:raise ValueError('EUROPEANA_API_KEY not configured')
        data=fetch_catalog('https://api.europeana.eu/record/v2/search.json?'+urlencode({'wskey':key,'query':q,'rows':limit,'start':(page-1)*limit+1,'media': 'true'}))
        more=int(data.get('totalResults',0))>page*limit
        for it in data.get('items',[]):
            first=lambda v: v[0] if isinstance(v,list) and v else (v if isinstance(v,str) else '')
            out.append(_entry(pid,it.get('id'),first(it.get('title')),first(it.get('guid')) or first(it.get('edmIsShownAt')),first(it.get('edmPreview')),first(it.get('year')),first(it.get('dcCreator'))))
    elif pid=='smithsonian':
        out,more=connmod.search_smithsonian(q,limit,page)
    return [x for x in out if x],more

@app.get('/api/discover')
def discover(q:str='',provider:str='smart',limit:int=24,page:int=1,event_id:str='jfk',collection_id:str='',min_score:float=2.0):
    q=q.strip()
    if not q:
        return {'query':'','provider':provider,'page':1,'has_more':False,'results':[],'catalog_links':[],
          'live_catalogs':list(SMART_PROVIDERS),'errors':[],'provider_status':[],
          'catalogs_requested':0,'catalogs_ok':0,'partial':False,'excluded_low_relevance':0,'original_downloads':0,
          'hint':'Type at least 2 characters and press FIND EVIDENCE. Try "JFK Dallas 1963", "USS Liberty", "Malcolm X".',
          'note':'Smart mode ranks catalog metadata only; no image recognition or automatic authentication. Art museums require explicit selection or art intent. No original media downloaded.'}
    if not 2<=len(q)<=180:raise HTTPException(400,'Enter a search phrase (2–180 characters)')
    if provider not in ('all','smart') and provider not in CATALOG_BY_ID:raise HTTPException(400,'Unknown provider')
    limit=max(1,min(limit,50));page=max(1,min(page,100))
    enabled=list(LIVE_PROVIDERS)+['smithsonian']
    if os.environ.get('EUROPEANA_API_KEY'):enabled.append('europeana')
    if provider=='smart':
        # Default global Discovery is evidence-first, not indiscriminate museum search.
        targets=list(SMART_PROVIDERS)
        if any(term in q.lower() for term in ART_TERMS):targets+=['aic','cleveland']
        if event_id not in {e[0] for e in EVENTS}:event_id='jfk'
        _,_,ev_groups=collection_config(event_id)
        valid=[x[0] for x in ev_groups]
        if collection_id not in valid:collection_id=valid[0]
    else:targets=enabled if provider=='all' else ([provider] if provider in enabled else [])
    results=[];errors=[];more=False;provider_status=[]
    if targets:
        with ThreadPoolExecutor(max_workers=min(5,len(targets))) as pool:
            tasks={pool.submit(search_provider,pid,q,limit,page,event_id):pid for pid in targets}
            for future in as_completed(tasks):
                pid=tasks[future]
                name=CATALOG_BY_ID[pid][1]
                try:
                    found,has_more=future.result();results.extend(found);more=more or has_more
                    provider_status.append({'id':pid,'name':name,'status':'ok','count':len(found)})
                except ProviderError as exc:
                    errors.append(f'{name}: {exc.kind}')
                    provider_status.append({'id':pid,'name':name,'status':'failed','count':0,'reason':exc.kind,'detail':exc.detail})
                except Exception as exc:
                    errors.append(f'{name}: {type(exc).__name__}')
                    provider_status.append({'id':pid,'name':name,'status':'failed','count':0,'reason':type(exc).__name__})
    provider_status.sort(key=lambda x:[x['status']!='ok',x['id']])
    failed=[p for p in provider_status if p['status']!='ok']
    if failed and provider_status:
        errors.append('Results are partial: ' + ', '.join(f"{p['name']} ({p.get('reason','failed')})" for p in failed)
                      + '. Other catalogs answered normally; retry later or search that catalog directly.')
    if provider not in ('all','smart') and not targets:
        errors.append('This catalog uses an external search page or requires an API key; no live results are claimed.')
    removed=0
    if provider=='smart':
        ranked=[]
        for item in results:
            item['relevance']=relevance(item,q,event_id,collection_id)
            if item['relevance']['score']>=min_score:ranked.append(item)
            else:removed+=1
        results=sorted(ranked,key=lambda x:(-x['relevance']['score'], {'Library of Congress':0,'Wikimedia Commons':1,'Internet Archive':3}.get(x['provider'],2)))
    links=[{'id':pid,'name':name,'url':SEARCH_LINKS[pid]+quote(q)} for pid,name,mode,_ in CATALOGS if pid in SEARCH_LINKS and (provider in ('all','smart') or provider==pid)]
    return {'query':q,'provider':provider,'page':page,'has_more':more,'results':results[:250], 'catalog_links':links,
      'live_catalogs':targets,'errors':errors,'provider_status':provider_status,
      'catalogs_requested':len(targets),'catalogs_ok':len([p for p in provider_status if p['status']=='ok']),
      'partial':bool(failed) and bool(provider_status),
      'excluded_low_relevance':removed,'original_downloads':0,
      'note':'Smart mode ranks catalog metadata only; no image recognition or automatic authentication. Art museums require explicit selection or art intent. No original media downloaded.'}

class DiscoveryBatch(BaseModel):
    event_id:str
    items:list[CandidateInput]=Field(min_length=1,max_length=50)

@app.post('/api/discover/save')
def save_discovery(batch:DiscoveryBatch):
    if any(x.event_id!=batch.event_id for x in batch.items):raise HTTPException(400,'Event mismatch')
    saved=0; existing=0
    for item in batch.items:
        result=add_candidate(item)
        if result['existing']:existing+=1
        else:saved+=1
    return {'saved':saved,'existing':existing,'original_downloads':0}


# Spatial Scout: metadata-only research leads, not automatic original acquisition.
SPATIAL_REGISTRY = [
 {'id':'usgs','name':'USGS National Map / 3DEP','types':['terrain','lidar','elevation'],'url':'https://apps.nationalmap.gov/downloader/','access':'public portal; dataset-specific access','integration':'catalog_link'},
 {'id':'opentopo','name':'OpenTopography','types':['lidar','point_cloud','terrain'],'url':'https://portal.opentopography.org/','access':'account/API key for some services; dataset-specific terms','integration':'catalog_link'},
 {'id':'osm','name':'OpenStreetMap','types':['building_footprint','roads','map'],'url':'https://www.openstreetmap.org/','access':'public website; follow usage policies','integration':'map_link'},
 {'id':'loc','name':'Library of Congress Maps','types':['historical_map','architectural_drawing','photo'],'url':'https://www.loc.gov/maps/','access':'public catalog; rights vary','integration':'catalog_link'},
 {'id':'habs','name':'Historic American Buildings Survey / HAER / HALS','types':['floor_plan','measured_drawing','historical_photo'],'url':'https://www.loc.gov/pictures/collection/hh/','access':'public catalog; rights vary','integration':'catalog_link'},
 {'id':'smithsonian3d','name':'Smithsonian 3D Digitization','types':['3d_mesh','photogrammetry','3d_scan'],'url':'https://3d.si.edu/','access':'model-specific downloads and licensing','integration':'catalog_link'},
 {'id':'cyark','name':'CyArk','types':['photogrammetry','point_cloud','virtual_tour'],'url':'https://www.cyark.org/','access':'access and reuse vary by project','integration':'catalog_link'},
 {'id':'sketchfab','name':'Sketchfab','types':['3d_mesh','photogrammetry','virtual_tour'],'url':'https://sketchfab.com/search','access':'license and download availability vary; API policies apply','integration':'catalog_link'},
 {'id':'internetarchive','name':'Internet Archive','types':['historical_map','video','photo','document'],'url':'https://archive.org/','access':'public metadata; rights vary','integration':'existing_visual_adapter'},
 {'id':'nara','name':'National Archives Catalog','types':['historical_map','aerial_photo','building_plan','photo'],'url':'https://catalog.archives.gov/','access':'API key may be required; check current policy','integration':'catalog_link'},
 {'id':'dallasgis','name':'Dallas GIS / Open Data','types':['parcel','building_footprint','roads'],'url':'https://www.dallasopendata.com/','access':'dataset-specific','integration':'catalog_link'},
 {'id':'texasgeo','name':'Texas State Library and Archives Commission','types':['aerial_photo','lidar','terrain'],'url':registry_url('tsl','https://www.tsl.texas.gov/'),'access':'dataset-specific','integration':'catalog_link','note':'Formerly Texas Natural Resources Information System; that host no longer resolves.'},
 {'id':'nli','name':'National Library of Israel','types':['historical_map','photo','document'],'url':'https://www.nli.org.il/en','access':'rights and access vary','integration':'catalog_link'},
 {'id':'surveyisrael','name':'Survey of Israel','types':['map','terrain','aerial_photo'],'url':'https://www.govmap.gov.il/','access':'check service and reuse restrictions','integration':'catalog_link'},
 {'id':'europeana','name':'Europeana','types':['historical_map','photo','3d_mesh'],'url':'https://www.europeana.eu/','access':'API key for programmatic access; rights vary','integration':'existing_keyed_adapter'},
]
SPATIAL_TYPES = ['photo','video','historical_map','modern_map','aerial_photo','terrain','lidar','point_cloud','3d_mesh','photogrammetry','virtual_tour','360_panorama','floor_plan','measured_drawing','building_footprint','roads','audio','document']
SPATIAL_FORMATS = ['glb','gltf','fbx','obj','usd','usdz','e57','las','laz','ply','geotiff','geojson','3dtiles','jpg','png','mp4','pdf','other','unknown']

def init_spatial():
 with connect() as c:
  c.execute("""CREATE TABLE IF NOT EXISTS spatial_leads(id TEXT PRIMARY KEY,event_id TEXT NOT NULL,title TEXT NOT NULL,location_name TEXT DEFAULT '',latitude REAL,longitude REAL,altitude_m REAL,coordinate_reference TEXT DEFAULT 'EPSG:4326',coordinate_accuracy_m REAL,capture_date TEXT DEFAULT '',depicted_date TEXT DEFAULT '',asset_type TEXT NOT NULL,format TEXT DEFAULT 'unknown',source_name TEXT DEFAULT '',source_url TEXT NOT NULL,rights TEXT DEFAULT 'unknown',historical_accuracy TEXT DEFAULT 'unassessed',verification TEXT DEFAULT 'unreviewed',notes TEXT DEFAULT '',status TEXT DEFAULT 'discovered',created_at TEXT NOT NULL)""")
  c.execute('CREATE INDEX IF NOT EXISTS idx_spatial_event ON spatial_leads(event_id)')
init_spatial()

class SpatialLeadInput(BaseModel):
 event_id:str
 title:str
 location_name:str=''
 latitude:float|None=None
 longitude:float|None=None
 altitude_m:float|None=None
 coordinate_reference:str='EPSG:4326'
 coordinate_accuracy_m:float|None=None
 capture_date:str=''
 depicted_date:str=''
 asset_type:str='photo'
 format:str='unknown'
 source_name:str=''
 source_url:str
 rights:str='unknown'
 historical_accuracy:str='unassessed'
 verification:str='unreviewed'
 notes:str=''

@app.get('/api/spatial/providers')
def spatial_providers():
 return {'providers':SPATIAL_REGISTRY,'asset_types':SPATIAL_TYPES,'formats':SPATIAL_FORMATS,'note':'These are scout destinations, not integrated spatial search APIs.'}

@app.get('/api/spatial/dossier/{event_id}')
def spatial_dossier(event_id:str):
 with connect() as c:
  event=c.execute('SELECT * FROM events WHERE id=?',(event_id,)).fetchone()
  if not event: raise HTTPException(404,'Event not found')
  leads=[dict(r) for r in c.execute('SELECT * FROM spatial_leads WHERE event_id=? ORDER BY created_at DESC',(event_id,))]
 return {'event':dict(event),'leads':leads,'providers':SPATIAL_REGISTRY,'asset_types':SPATIAL_TYPES,'formats':SPATIAL_FORMATS,'originals_downloaded':0}

@app.post('/api/spatial/leads',status_code=201)
def add_spatial_lead(item:SpatialLeadInput):
 if not item.title.strip() or len(item.title)>300:raise HTTPException(422,'Invalid title')
 if item.asset_type not in SPATIAL_TYPES or item.format not in SPATIAL_FORMATS:raise HTTPException(422,'Unknown asset type or format')
 if not valid_http_url(item.source_url):raise HTTPException(422,'A public HTTP(S) source URL is required')
 if item.latitude is not None and not -90<=item.latitude<=90:raise HTTPException(422,'Latitude out of range')
 if item.longitude is not None and not -180<=item.longitude<=180:raise HTTPException(422,'Longitude out of range')
 if item.coordinate_accuracy_m is not None and item.coordinate_accuracy_m<0:raise HTTPException(422,'Accuracy cannot be negative')
 with connect() as c:
  if not c.execute('SELECT 1 FROM events WHERE id=?',(item.event_id,)).fetchone():raise HTTPException(404,'Event not found')
  existing=c.execute('SELECT id FROM spatial_leads WHERE event_id=? AND source_url=?',(item.event_id,item.source_url)).fetchone()
  if existing:return {'id':existing['id'],'existing':True,'downloaded':False}
  identifier=str(uuid.uuid4()); values=item.model_dump()
  c.execute('INSERT INTO spatial_leads('+','.join(['id',*values.keys(),'created_at'])+') VALUES('+','.join('?' for _ in range(len(values)+2))+')',(identifier,*values.values(),now()))
 return {'id':identifier,'existing':False,'downloaded':False}

@app.get('/api/spatial/export/{event_id}')
def spatial_export(event_id:str):
 data=spatial_dossier(event_id)
 return {'schema':'wne-spatial-dossier-1','event':data['event'],'features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[x['longitude'],x['latitude']]} if x['longitude'] is not None and x['latitude'] is not None else None,'properties':{k:v for k,v in x.items() if k not in ('latitude','longitude')}} for x in data['leads']],'note':'Metadata export only; not an Unreal level or downloadable model.'}


# Event collections: explicit membership; no automatic verification or acquisition.
def ensure_collection_tables():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS collection_memberships (
            event_id TEXT NOT NULL,collection_id TEXT NOT NULL,record_type TEXT NOT NULL,
            record_id TEXT NOT NULL,assigned_at TEXT NOT NULL,
            PRIMARY KEY(record_type,record_id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS scout_runs (
            id TEXT PRIMARY KEY,event_id TEXT NOT NULL,collection_id TEXT NOT NULL,
            query TEXT NOT NULL,provider TEXT NOT NULL,status TEXT NOT NULL,
            result_count INTEGER NOT NULL DEFAULT 0,error TEXT DEFAULT '',created_at TEXT NOT NULL)""")
ensure_collection_tables()

def collection_config(event_id):
    event=next((e for e in EVENTS if e[0]==event_id),None)
    if not event:raise HTTPException(404,'Unknown event')
    config=json.loads((ROOT/'event_collections.json').read_text(encoding='utf-8'))
    groups=(config.get('overrides') or {}).get(event_id)
    if not groups:
        groups=(config.get('category_segments') or {}).get(event[3])
    if not groups:
        groups=config['baseline']
    return event,config,groups

@app.get('/api/events/{event_id}/collections')
def event_collections(event_id:str):
    event,config,groups=collection_config(event_id)
    with connect() as c:
        memberships=[dict(r) for r in c.execute('SELECT * FROM collection_memberships WHERE event_id=?',(event_id,))]
        runs=[dict(r) for r in c.execute('SELECT * FROM scout_runs WHERE event_id=? ORDER BY created_at DESC LIMIT 50',(event_id,))]
        counts={}
        for t in ('assets','candidates'):
            counts[t]=c.execute(f'SELECT COUNT(*) FROM {t} WHERE event_id=?',(event_id,)).fetchone()[0]
    return {'event':{'id':event[0],'name':event[1],'year':event[2]},
        'collections':[{'id':g[0],'name':g[1],'scope':g[2],
          'asset_count':sum(m['collection_id']==g[0] and m['record_type']=='assets' for m in memberships),
          'lead_count':sum(m['collection_id']==g[0] and m['record_type']=='candidates' for m in memberships),
          'status':'research_scaffold'} for g in groups],
        'sources':[{'name':a,'url':b,'focus':c,'access':d} for a,b,c,d in config['jfk_sources']] if event_id=='jfk' else [],
        'unassigned':{t:counts[t]-sum(m['record_type']==t for m in memberships) for t in counts},
        'recent_scout_runs':runs,
        'disclaimer':'Research scaffolds and leads are not verified archival holdings; original media is never downloaded by scouting.'}

class CollectionAssignment(BaseModel):
    event_id:str
    collection_id:str
    record_type:Literal['assets','candidates']
    record_id:str

@app.post('/api/collections/assign')
def assign_collection(item:CollectionAssignment):
    _,_,groups=collection_config(item.event_id)
    if item.collection_id not in {g[0] for g in groups}:raise HTTPException(400,'Unknown subcollection for event')
    with connect() as c:
        found=c.execute(f'SELECT id FROM {item.record_type} WHERE id=? AND event_id=?',(item.record_id,item.event_id)).fetchone()
        if not found:raise HTTPException(404,'Record does not belong to event')
        c.execute("""INSERT INTO collection_memberships(event_id,collection_id,record_type,record_id,assigned_at)
          VALUES(?,?,?,?,?) ON CONFLICT(record_type,record_id) DO UPDATE SET
          event_id=excluded.event_id,collection_id=excluded.collection_id,assigned_at=excluded.assigned_at""",
          (item.event_id,item.collection_id,item.record_type,item.record_id,now()))
    return {'assigned':True,'original_downloads':0}

@app.get('/api/events/{event_id}/collections/{collection_id}/records')
def collection_records(event_id:str,collection_id:str):
    _,_,groups=collection_config(event_id)
    if collection_id not in {g[0] for g in groups}:raise HTTPException(404,'Unknown collection')
    records=[]
    with connect() as c:
        for m in c.execute('SELECT record_type,record_id FROM collection_memberships WHERE event_id=? AND collection_id=?',(event_id,collection_id)):
            r=c.execute(f'SELECT * FROM {m["record_type"]} WHERE id=? AND event_id=?',(m['record_id'],event_id)).fetchone()
            if r:
                x=dict(r);x['record_type']=m['record_type'];records.append(x)
    return {'items':records,'original_downloads':0}

class ScoutRequest(BaseModel):
    event_id:str
    collection_id:str
    provider:Literal['loc','locpictures','commons','internetarchive','openverse','flickr','smithsonian']='loc'
    query:str=Field(min_length=3,max_length=180)
    limit:int=Field(default=15,ge=1,le=30)

@app.post('/api/collections/scout')
def scout_collection(req:ScoutRequest):
    _,_,groups=collection_config(req.event_id)
    if req.collection_id not in {g[0] for g in groups}:raise HTTPException(400,'Unknown collection')
    if len(req.query.strip())<3:raise HTTPException(400,'Search phrase too short')
    rid=uuid.uuid4().hex
    try:
        found,_=search_provider(req.provider,req.query,req.limit,1)
        status='complete';error=''
    except Exception as exc:
        found=[];status='failed';error=type(exc).__name__
    with connect() as c:
        c.execute('INSERT INTO scout_runs(id,event_id,collection_id,query,provider,status,result_count,error,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
          (rid,req.event_id,req.collection_id,req.query,req.provider,status,len(found),error,now()))
    return {'run_id':rid,'status':status,'error':error,'results':found,'saved':0,'original_downloads':0,
      'note':'Search results are unverified previews; explicitly save selected leads to the collection.'}

class ScoutSave(BaseModel):
    event_id:str
    collection_id:str
    items:list[CandidateInput]=Field(min_length=1,max_length=50)

@app.post('/api/collections/scout/save')
def save_scout(req:ScoutSave):
    _,_,groups=collection_config(req.event_id)
    if req.collection_id not in {g[0] for g in groups}:raise HTTPException(400,'Unknown collection')
    if any(x.event_id!=req.event_id for x in req.items):raise HTTPException(400,'Event mismatch')
    ids=[]
    for item in req.items:
        result=add_candidate(item)
        # Reused candidates may already be assigned elsewhere; user is explicitly selecting new collection.
        cid=result['id']
        assign_collection(CollectionAssignment(event_id=req.event_id,collection_id=req.collection_id,record_type='candidates',record_id=cid))
        ids.append(cid)
    return {'assigned':len(ids),'ids':ids,'original_downloads':0}

# v1.2: Multi-catalog scouting and duplicate-safe lead triage.
# Searches fetch catalog metadata only. They never fetch original media.
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode as _urlencode
import unicodedata

MULTI_SCOUT_PROVIDERS=('loc','commons','internetarchive','aic','cleveland')
def normalized_source(url):
    p=urlsplit(url.strip())
    if p.scheme not in ('http','https'):return ''
    host=(p.hostname or '').lower().removeprefix('www.')
    path=p.path.rstrip('/') or '/'
    ignored={'utm_source','utm_medium','utm_campaign','utm_term','utm_content','fbclid','gclid'}
    qs=sorted((k,v) for k,v in parse_qsl(p.query) if k.lower() not in ignored)
    return urlunsplit(('https',host,path,_urlencode(qs),''))
def title_fingerprint(title):
    text=unicodedata.normalize('NFKC',str(title)).casefold()
    return ' '.join(re.findall(r'\w+',text))[:160]

class MultiScoutRequest(BaseModel):
    event_id:str
    collection_id:str
    query:str=Field(min_length=3,max_length=180)
    providers:list[Literal['loc','locpictures','commons','openverse','flickr','internetarchive','smithsonian','aic','cleveland']]=Field(default_factory=lambda:list(MULTI_SCOUT_PROVIDERS),min_length=1,max_length=9)
    limit_per_provider:int=Field(default=12,ge=1,le=30)

@app.post('/api/collections/scout/multi')
def multi_scout(req:MultiScoutRequest):
    _,_,groups=collection_config(req.event_id)
    if req.collection_id not in {g[0] for g in groups}:raise HTTPException(400,'Unknown collection')
    providers=list(dict.fromkeys(req.providers))
    results=[];statuses={};seen_urls=set();seen_titles=set()
    with ThreadPoolExecutor(max_workers=min(len(providers),5)) as pool:
        futures={pool.submit(search_provider,p,req.query,req.limit_per_provider,1):p for p in providers}
        for future in as_completed(futures):
            provider=futures[future]
            try:
                found,_=future.result()
                statuses[provider]={'status':'ok','count':len(found)}
                results.extend((provider,x) for x in found)
            except Exception as exc:
                statuses[provider]={'status':'failed','error':type(exc).__name__}
    unique=[]
    for provider,item in sorted(results,key=lambda x:(providers.index(x[0]),x[1].get('title',''))):
        url=normalized_source(item.get('source_url',''))
        if not url:continue
        # Exact title matches alone can be different works; only URL dedupes automatically.
        if url in seen_urls:continue
        seen_urls.add(url)
        item=dict(item);item['duplicate_hint']=False
        title=title_fingerprint(item.get('title',''))
        if title and title in seen_titles:item['duplicate_hint']=True
        seen_titles.add(title)
        item['authenticity_lane']='unverified'
        unique.append(item)
    with connect() as c:
        for provider in providers:
            st=statuses[provider]
            c.execute('INSERT INTO scout_runs(id,event_id,collection_id,query,provider,status,result_count,error,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
              (uuid.uuid4().hex,req.event_id,req.collection_id,req.query,provider,st['status'],st.get('count',0),st.get('error',''),now()))
        existing={normalized_source(r['source_url']) for r in c.execute('SELECT source_url FROM candidates WHERE event_id=?',(req.event_id,))}
    for item in unique:
        item['already_saved']=normalized_source(item['source_url']) in existing
    return {'results':unique,'providers':statuses,'raw_results':len(results),
        'unique_results':len(unique),'existing_leads':sum(x['already_saved'] for x in unique),
        'original_downloads':0,
        'note':'Metadata-only search; results unverified. Same-title results are flagged, not deleted. Explicitly select leads to save.'}

@app.get('/api/events/{event_id}/collections/coverage')
def collection_coverage(event_id:str):
    event,config,groups=collection_config(event_id)
    with connect() as c:
        rows=[dict(r) for r in c.execute('SELECT record_type,record_id,collection_id FROM collection_memberships WHERE event_id=?',(event_id,))]
        statuses={}
        for g in groups:
            members=[m for m in rows if m['collection_id']==g[0]]
            verified=0;recreations=0;unverified=0
            for m in members:
                t=m['record_type']
                if t not in ('assets','candidates'):continue
                item=c.execute(f'SELECT authenticity_lane FROM {t} WHERE id=? AND event_id=?',(m['record_id'],event_id)).fetchone()
                if item:
                    lane=item['authenticity_lane']
                    if lane=='archive':verified+=1
                    elif lane=='recreation':recreations+=1
                    else:unverified+=1
            statuses[g[0]]={'verified':verified,'unverified':unverified,'recreations':recreations,'total':verified+unverified+recreations}
    return {'event_id':event_id,'collections':statuses,
        'note':'Verified means manually labeled with provenance basis; no automated forensic verification.'}

# v1.3: explainable, non-destructive review queue for event collection assignments.
# Suggestions are never applied automatically and do not assert historical authenticity.
STOPWORDS={'the','and','for','with','from','that','this','into','about','today','photography','records','photographs','images','official','historical','collection','investigation','evidence','later','events','event','press','government'}
def keyword_set(value):
    return {w for w in re.findall(r'[a-z0-9]{3,}',str(value).casefold()) if w not in STOPWORDS}

def suggest_collection(title,description,groups):
    words=keyword_set(title+' '+description)
    ranked=[]
    for group_id,name,scope in groups:
        # Match against the curated subgroup's description, never against the user's political thesis.
        group_words=keyword_set(name+' '+scope)
        overlap=sorted(words & group_words)
        ranked.append((len(overlap),group_id,name,overlap))
    ranked.sort(key=lambda r:(-r[0],r[1]))
    best=ranked[0]
    # Ambiguity is intentionally surfaced for human review.
    tied=sum(x[0]==best[0] for x in ranked)>1
    return {'suggested_collection_id':best[1] if best[0]>0 and not tied else None,
            'suggested_collection_name':best[2] if best[0]>0 and not tied else '',
            'matched_terms':best[3] if best[0]>0 and not tied else [],
            'confidence':'low' if best[0]==1 and not tied else ('medium' if best[0]>1 and not tied else 'none'),
            'needs_manual_choice':best[0]==0 or tied}

@app.get('/api/events/{event_id}/triage')
def triage_event(event_id:str,limit:int=100):
    if not 1<=limit<=500:raise HTTPException(400,'Limit must be 1–500')
    event,_,groups=collection_config(event_id)
    items=[]
    with connect() as c:
        for table in ('assets','candidates'):
            rows=c.execute(f'''SELECT r.* FROM {table} r LEFT JOIN collection_memberships m
              ON m.record_type=? AND m.record_id=r.id WHERE r.event_id=? AND m.record_id IS NULL
              ORDER BY r.created_at DESC LIMIT ?''',(table,event_id,limit)).fetchall()
            for row in rows:
                d=dict(row)
                suggestion=suggest_collection(d.get('title') or d.get('filename') or '',
                     (d.get('description') or '')+' '+(d.get('source_name') or ''),groups)
                items.append({'id':d['id'],'record_type':table,'title':d.get('title') or d.get('filename') or 'Untitled',
                  'source_url':d.get('source_url') or '', 'authenticity_lane':d.get('authenticity_lane','unverified'),
                  **suggestion})
    return {'event_id':event_id,'items':items[:limit], 'total_returned':len(items[:limit]),
       'available_collections':[{'id':g[0],'name':g[1]} for g in groups],
       'note':'Keyword-based suggestions only; nothing assigned without explicit review.'}

class TriageAssignment(BaseModel):
    record_type:Literal['assets','candidates']
    record_id:str
    collection_id:str
class TriageBatch(BaseModel):
    event_id:str
    assignments:list[TriageAssignment]=Field(min_length=1,max_length=50)
@app.post('/api/events/triage/assign')
def triage_assign(req:TriageBatch):
    _,_,groups=collection_config(req.event_id)
    allowed={g[0] for g in groups}
    if any(x.collection_id not in allowed for x in req.assignments):raise HTTPException(400,'Unknown collection')
    with connect() as c:
        for item in req.assignments:
            row=c.execute(f'SELECT id FROM {item.record_type} WHERE id=? AND event_id=?',(item.record_id,req.event_id)).fetchone()
            if not row:raise HTTPException(404,'Record does not belong to event')
        for item in req.assignments:
            c.execute('''INSERT INTO collection_memberships(event_id,collection_id,record_type,record_id,assigned_at)
              VALUES(?,?,?,?,?) ON CONFLICT(record_type,record_id) DO UPDATE SET
              event_id=excluded.event_id,collection_id=excluded.collection_id,assigned_at=excluded.assigned_at''',
              (req.event_id,item.collection_id,item.record_type,item.record_id,now()))
    return {'assigned':len(req.assignments),'original_downloads':0,'authenticity_changes':0}

@app.get('/api/events/{event_id}/collections/manifest')
def export_collection_manifest(event_id:str):
    event,config,groups=collection_config(event_id)
    output=[]
    with connect() as c:
        for gid,name,scope in groups:
            records=[]
            for m in c.execute('SELECT record_type,record_id FROM collection_memberships WHERE event_id=? AND collection_id=?',(event_id,gid)).fetchall():
                typ=m['record_type']
                if typ not in ('assets','candidates'):continue
                r=c.execute(f'SELECT * FROM {typ} WHERE id=? AND event_id=?',(m['record_id'],event_id)).fetchone()
                if r:
                    d=dict(r)
                    records.append({'id':d['id'],'record_type':typ,'title':d.get('title') or d.get('filename'),
                        'source_url':d.get('source_url'),'source_name':d.get('source_name'),
                        'authenticity_lane':d.get('authenticity_lane','unverified'),
                        'authenticity_basis':d.get('authenticity_basis',''),
                        'rights':d.get('rights',''),'original_record_url':d.get('original_record_url','')})
            output.append({'id':gid,'name':name,'scope':scope,'records':records})
    return {'schema':'wne-event-collections-1','event':{'id':event[0],'name':event[1]},
        'collections':output,'original_files_embedded':False,
        'warning':'Archive classification reflects human review, not independent forensic certification. Rights must be checked per record.'}


# Map workspace: curated contextual site anchors are not evidence or measured camera positions.
SITE_ANCHORS = {
 'jfk': [
  {'id':'dealey-plaza','name':'Dealey Plaza (general site)','lat':32.77903,'lon':-96.80867,'precision':'approximate site center','period':'1963 and present','note':'Contextual geographic anchor only; not a shot, witness, or camera location'},
  {'id':'depository','name':'Former Texas School Book Depository (building)','lat':32.77987,'lon':-96.80848,'precision':'approximate building location','period':'1963 and present','note':'Building anchor; not a particular window or camera position'},
  {'id':'texas-theatre','name':'Texas Theatre (building)','lat':32.7431,'lon':-96.8258,'precision':'approximate building location','period':'1963 and present','note':'Contextual location; verify exact entrance before spatial reconstruction'},
  {'id':'dallas-police','name':'Dallas Police headquarters (historic location)','lat':32.7812,'lon':-96.7984,'precision':'approximate vicinity','period':'1963','note':'Historic headquarters location requires independent verification; not suitable for precise reconstruction'}
 ]
}
@app.get('/api/spatial/map/{event_id}')
def spatial_map(event_id:str):
 with connect() as c:
  event=c.execute('SELECT id,name,year FROM events WHERE id=?',(event_id,)).fetchone()
  if not event:raise HTTPException(404,'Event not found')
  leads=[dict(x) for x in c.execute('SELECT id,title,location_name,latitude,longitude,coordinate_accuracy_m,coordinate_reference,source_url,verification,historical_accuracy,depicted_date,capture_date,asset_type FROM spatial_leads WHERE event_id=? AND latitude IS NOT NULL AND longitude IS NOT NULL',(event_id,))]
 features=[]
 for x in SITE_ANCHORS.get(event_id,[]):
  features.append({'type':'Feature','geometry':{'type':'Point','coordinates':[x['lon'],x['lat']]},'properties':{'id':x['id'],'name':x['name'],'type':'contextual_site','precision':x['precision'],'period':x['period'],'note':x['note'],'evidence':False}})
 for x in leads:
  features.append({'type':'Feature','geometry':{'type':'Point','coordinates':[x['longitude'],x['latitude']]},'properties':{'id':x['id'],'name':x['title'],'type':'research_lead','precision':x['coordinate_accuracy_m'],'crs':x['coordinate_reference'],'verification':x['verification'],'historical_accuracy':x['historical_accuracy'],'depicted_date':x['depicted_date'],'capture_date':x['capture_date'],'source_url':x['source_url'],'asset_type':x['asset_type'],'evidence':False}})
 return {'type':'FeatureCollection','features':features,'event':dict(event),'disclaimer':'Approximate contextual anchors and unverified user-entered leads. Not georeferenced forensic evidence. No original downloads.'}


# v1.5: historical-versus-modern location layers and evidence-linked camera comparisons.
# These are user-curated research annotations, not automatically validated geometry.
def init_camera_pairs():
 with connect() as c:
  c.execute("""CREATE TABLE IF NOT EXISTS camera_pairs (
    id TEXT PRIMARY KEY, event_id TEXT NOT NULL, title TEXT NOT NULL,
    historical_source_url TEXT NOT NULL, modern_source_url TEXT NOT NULL,
    historical_date TEXT DEFAULT '', modern_date TEXT DEFAULT '',
    latitude REAL, longitude REAL, bearing_degrees REAL,
    coordinate_accuracy_m REAL, confidence TEXT NOT NULL DEFAULT 'unverified',
    historical_authenticity TEXT NOT NULL DEFAULT 'unverified',
    rights_historical TEXT NOT NULL DEFAULT 'unknown',rights_modern TEXT NOT NULL DEFAULT 'unknown',
    method TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""")
  c.execute('CREATE INDEX IF NOT EXISTS idx_camera_pairs_event ON camera_pairs(event_id)')
init_camera_pairs()

class CameraPairInput(BaseModel):
 event_id:str
 title:str=Field(min_length=3,max_length=240)
 historical_source_url:str
 modern_source_url:str
 historical_date:str=''
 modern_date:str=''
 latitude:float|None=None
 longitude:float|None=None
 bearing_degrees:float|None=None
 coordinate_accuracy_m:float|None=None
 confidence:Literal['unverified','approximate','documented']='unverified'
 historical_authenticity:Literal['unverified','archive','recreation']='unverified'
 rights_historical:str='unknown'
 rights_modern:str='unknown'
 method:str=''
 notes:str=''

@app.post('/api/spatial/camera-pairs',status_code=201)
def create_camera_pair(item:CameraPairInput):
 if not any(e[0]==item.event_id for e in EVENTS):raise HTTPException(404,'Event not found')
 for url in (item.historical_source_url,item.modern_source_url):
  if not valid_http_url(url):raise HTTPException(400,'Valid source URLs required')
 if (item.latitude is None)!=(item.longitude is None):raise HTTPException(400,'Both coordinates required')
 if item.latitude is not None and not(-90<=item.latitude<=90 and -180<=item.longitude<=180):raise HTTPException(400,'Invalid coordinates')
 if item.bearing_degrees is not None and not(0<=item.bearing_degrees<360):raise HTTPException(400,'Bearing must be 0–359.999 degrees')
 if item.coordinate_accuracy_m is not None and item.coordinate_accuracy_m<0:raise HTTPException(400,'Invalid accuracy')
 if item.confidence=='documented' and (not item.method.strip() or not item.coordinate_accuracy_m):raise HTTPException(400,'Documented camera position requires method and accuracy')
 values=item.model_dump();identifier=uuid.uuid4().hex
 with connect() as c:
  c.execute('INSERT INTO camera_pairs ('+','.join(['id',*values.keys(),'created_at'])+') VALUES ('+','.join('?' for _ in range(len(values)+2))+')',(identifier,*values.values(),now()))
 return {'id':identifier,'status':'saved_metadata_only','original_downloads':0}

@app.get('/api/spatial/camera-pairs/{event_id}')
def list_camera_pairs(event_id:str):
 if not any(e[0]==event_id for e in EVENTS):raise HTTPException(404,'Event not found')
 with connect() as c:
  items=[dict(r) for r in c.execute('SELECT * FROM camera_pairs WHERE event_id=? ORDER BY created_at DESC',(event_id,))]
 return {'event_id':event_id,'items':items,'original_downloads':0,
  'warning':'Paired sources are research references, not authenticated matches. Modern scenes can differ from historical structures.'}

@app.get('/api/spatial/layers/{event_id}')
def spatial_layers(event_id:str):
 data=spatial_map(event_id)
 pairs=list_camera_pairs(event_id)['items']
 features=[]
 for f in data['features']:
  p=f['properties'];period=p.get('period','')
  if p['type']=='contextual_site':layer='contextual'
  elif p.get('depicted_date') and str(p['depicted_date'])[:4].isdigit() and int(str(p['depicted_date'])[:4])<=1970:layer='historical_lead'
  else:layer='modern_or_undated_lead'
  f['properties']['layer']=layer
  features.append(f)
 for pair in pairs:
  if pair['latitude'] is None:continue
  features.append({'type':'Feature','geometry':{'type':'Point','coordinates':[pair['longitude'],pair['latitude']]},
   'properties':{'id':pair['id'],'name':pair['title'],'type':'camera_pair','layer':'camera_pairs',
    'confidence':pair['confidence'],'precision':pair['coordinate_accuracy_m'],'bearing_degrees':pair['bearing_degrees'],
    'historical_source_url':pair['historical_source_url'],'modern_source_url':pair['modern_source_url'],
    'historical_authenticity':pair['historical_authenticity'],'evidence':False}})
 return {'type':'FeatureCollection','event':data['event'],'features':features,'layers':{
  'contextual':'Approximate geographic context, not historical proof',
  'historical_lead':'Lead with pre-1971 depicted date, not verified imagery',
  'modern_or_undated_lead':'Modern or unknown period; date alone is not authenticated',
  'camera_pairs':'Human-curated comparisons; camera match not independently confirmed'},
  'disclaimer':'All coordinates and matches require provenance review. No original downloads.'}


# v1.6 relevance-aware retrieval: contextual expansion + transparent lexical reranking.
# This is lightweight semantic-intent matching, not neural embedding similarity.
ART_PROVIDERS={'aic','cleveland'}
DEFAULT_PROVIDERS=('loc','locpictures','commons','internetarchive','openverse')
ART_TERMS={'painting','sculpture','printmaking','fine art','artwork','museum art','art history','illustration'}
# v2.7: per-subcollection intent profiles for every seeded event. These are transparent
# lexical defaults, not embeddings or historical authentication.
def _event_terms(value):
    return [t for t in re.findall(r"[a-z0-9]+", str(value or '').lower())
            if len(t) > 2 and t not in {'the','and','for','with','from','that','this'}]

def _default_intent_profile(event_id, collection_id):
    event, _, groups = collection_config(event_id)
    group = next(g for g in groups if g[0] == collection_id)
    canonical = f"{event[1]} {group[1]} {event[2]}"
    positive = tuple(dict.fromkeys(_event_terms(event[1]) + _event_terms(group[1]) + _event_terms(group[2])))
    negative = () if collection_id in ('press-context', 'journalists-artists') else ('painting', 'sculpture', 'portrait')
    return (canonical, positive, negative)

INTENT_PROFILES = {'jfk': {
 '1963-11-22': ('JFK assassination Dealey Plaza motorcade November 22 1963', ('motorcade', 'dealey', 'kennedy', 'dallas', 'elm street', '1963', 'witness', 'depository'), ('painting', 'portrait', 'sculpture')),
 'dealey-then-now': ('Dealey Plaza Dallas Elm Street modern photographs', ('dealey', 'plaza', 'elm street', 'dallas', 'depository', 'street view', 'panorama'), ('painting', 'portrait')),
 'warren': ('Warren Commission JFK assassination exhibits 1964', ('warren', 'commission', 'exhibit', 'kennedy', 'evidence', 'ballistic'), ('painting', 'sculpture')),
 'fbi-secret-service': ('JFK assassination FBI Secret Service investigation 1963', ('secret service', 'fbi', 'agent', 'investigation', 'kennedy', 'dallas'), ('painting', 'sculpture')),
 'church-hsca': ('JFK assassination HSCA House Select Committee 1978 Church Committee', ('hsca', 'church committee', 'house select', 'hearing', 'kennedy', 'investigation'), ('painting', 'sculpture')),
 'journalists-artists': ('JFK assassination Dallas photojournalism documentary 1963', ('photojournalism', 'press', 'documentary', 'dallas', 'kennedy', 'photograph'), ())
}}
for _eid, _name, _year, _category in EVENTS:
    if _eid == 'jfk':
        continue
    INTENT_PROFILES[_eid] = {}
    _event, _config, _groups = collection_config(_eid)
    for _gid, _gname, _scope in _groups:
        INTENT_PROFILES[_eid][_gid] = _default_intent_profile(_eid, _gid)
def _terms(value):
    return re.findall(r"[a-z0-9]+",str(value or '').lower())
def _intent(event_id,collection_id,query):
    event,_,groups=collection_config(event_id)
    group=next((g for g in groups if g[0]==collection_id), groups[0] if groups else (collection_id,'',''))
    profile=INTENT_PROFILES.get(event_id,{}).get(collection_id)
    if profile:return profile
    return (f'{event[1]} {group[1]} {query}',tuple(_terms(event[1]+' '+group[1])),('painting','sculpture'))
def provider_policy(event_id,collection_id,query,include_art=False):
    _,_,groups=collection_config(event_id)
    if collection_id not in {g[0] for g in groups}:raise HTTPException(400,'Unknown collection')
    text=query.lower()
    art_intent=any(term in text for term in ART_TERMS) or (collection_id in ('journalists-artists','press-context') and any(x in text for x in ('art','illustration','poster')))
    active=list(DEFAULT_PROVIDERS)
    if include_art or art_intent:active+=['aic','cleveland']
    return active,('explicit art research' if art_intent else 'historical evidence prioritization')
def relevance(item,query,event_id,collection_id):
    canonical,positive,negative=_intent(event_id,collection_id,query)
    title=' '.join(_terms(item.get('title','')))
    desc=' '.join(_terms(item.get('notes','')))
    combined=title+' '+desc
    user=set(_terms(query));context=set(_terms(canonical))
    stop={'the','and','of','in','for','a','an','to','with','today','photography','photos','photograph','image','images','archive'}
    user-=stop;context-=stop
    title_tokens=set(_terms(title))
    matches=sorted(user & title_tokens)
    contextual=sorted(context & title_tokens)
    score=2.5*len(matches)+1.2*len(contextual)
    for phrase in positive:
        if phrase.lower() in combined:score+=3
    penalties=[]
    for phrase in negative:
        if phrase.lower() in title:
            score-=5;penalties.append(phrase)
    provider=item.get('id','').split(':')[0]
    if provider in ART_PROVIDERS and collection_id not in ('journalists-artists','press-context'):score-=6;penalties.append('fine-art provider')
    if item.get('fallback') and not matches:score-=4;penalties.append('commons category fallback without query match')
    # Generic query results should not be mislabeled evidence.
    return {'score':round(score,2),'matched_query_terms':matches,'matched_context_terms':contextual,'penalties':penalties,
            'method':'contextual lexical reranking; NOT image analysis or embedding-based semantic search'}
class SmartScoutRequest(BaseModel):
    event_id:str
    collection_id:str
    query:str=Field(min_length=3,max_length=180)
    include_art:bool=False
    limit_per_provider:int=Field(default=15,ge=1,le=30)
    min_score:float=Field(default=2,ge=-20,le=50)

@app.post('/api/collections/scout/smart')
def smart_scout(req:SmartScoutRequest):
    providers,reason=provider_policy(req.event_id,req.collection_id,req.query,req.include_art)
    intent,_,_=_intent(req.event_id,req.collection_id,req.query)
    # Keep the user's terms, expand only for a short or ambiguous query.
    expanded=req.query if len(_terms(req.query))>=5 else intent
    result=multi_scout(MultiScoutRequest(event_id=req.event_id,collection_id=req.collection_id,query=expanded,providers=providers,limit_per_provider=req.limit_per_provider))
    ranked=[]
    for item in result['results']:
        item['relevance']=relevance(item,req.query,req.event_id,req.collection_id)
        item['suggested_for_review']=item['relevance']['score']>=req.min_score
        ranked.append(item)
    ranked.sort(key=lambda x:(-x['relevance']['score'],x['title'].lower()))
    result.update({'results':ranked,'query_used':expanded,'policy':reason,
        'providers_selected':providers,'recommended_count':sum(x['suggested_for_review'] for x in ranked),
        'low_relevance_count':sum(not x['suggested_for_review'] for x in ranked),
        'ranking_method':'Context-aware keyword/phrase scoring; no vector embeddings or visual similarity. All results remain unverified.'})
    return result
@app.get('/api/collections/scout/policy/{event_id}/{collection_id}')
def scout_policy(event_id:str,collection_id:str,q:str=''):
    providers,reason=provider_policy(event_id,collection_id,q)
    intent,positive,negative=_intent(event_id,collection_id,q)
    return {'default_providers':providers,'excluded_by_default':sorted(ART_PROVIDERS-set(providers)),
        'reason':reason,'suggested_query':intent,'positive_terms':positive,'negative_terms':negative,
        'ranking_method':'contextual lexical matching, not embedding search'}


# v1.8 specialist research routing: official sources are catalog links, not falsely labeled live APIs.
# URLs now resolve through the shared link registry so retired pages are never shipped.
JFK_SPECIALISTS = {
 'dallas-police': ('Dallas Police JFK Collection','https://texashistory.unt.edu/explore/collections/jfkdp/','Police evidence / scene photography',('1963-11-22','fbi-secret-service','warren')),
 'sixth-floor': ('Sixth Floor Museum','https://www.jfk.org/?s=','Eyewitness films and photography',('1963-11-22','dealey-then-now','journalists-artists')),
 'nara-jfk': ('National Archives JFK Records','https://www.archives.gov/research/jfk/available-online','Commission and federal evidence',('warren','fbi-secret-service','church-hsca')),
 'nara-2025': ('National Archives JFK Releases','https://www.archives.gov/research/jfk/release-2025','Later document releases',('fbi-secret-service','church-hsca')),
 'mary-ferrell': ('Mary Ferrell Foundation','https://www.maryferrell.org/','Investigation and exhibits',('warren','fbi-secret-service','church-hsca')),
 'aarc': ('Assassination Archives & Research Center','https://www.aarclibrary.org/','Investigative and congressional records',('warren','church-hsca')),
 'smu': ('SMU Digital Collections','https://www.smu.edu/libraries/digitalcollections','Historic Dallas locations',('dealey-then-now',)),
 'commons-dealey': ('Wikimedia Dealey Plaza','https://commons.wikimedia.org/wiki/Category:Dealey_Plaza','Modern and historical views',('dealey-then-now','1963-11-22')),
 'loc-photos': ('Library of Congress Photographs','https://www.loc.gov/pictures/','Photographic collections',('1963-11-22','journalists-artists','warren')),
 'ap-images': ('AP Images','https://www.apimages.com/','Licensed editorial photos',('1963-11-22','journalists-artists'))
}
# v2.9: every event gets its own specialist routing from event_sources.json.
# Previously non-JFK events fell back to a generic list, which routed MLK to JFK sources.
def _event_priority_sources(event_id):
    ids=(EVENT_SOURCES.get('events') or {}).get(event_id) or []
    out=[]
    for sid in ids:
        entry=registry_source(sid)
        if not entry.get('url'): continue
        out.append({'id':sid,'name':entry.get('name',sid),'url':entry.get('url'),
                    'focus':entry.get('focus',''),'mode':entry.get('mode','catalog_link'),
                    'health':entry.get('health','unknown'),
                    'search_url':entry.get('search_url') or '','automated':False})
    return out

@app.get('/api/events/{event_id}/research-plan')
def event_research_plan(event_id:str,collection_id:str=''):
    event,config,groups=collection_config(event_id)
    group=next((g for g in groups if g[0]==collection_id),groups[0])
    intent,positive,negative=_intent(event_id,group[0],'')
    if event_id=='jfk':
        selected=[{'id':k,'name':v[0],'url':v[1],'focus':v[2],'mode':'external_catalog',
                   'health':registry_source({'dallas-police':'portal-texas','sixth-floor':'sixth-floor',
                     'nara-jfk':'nara-jfk','nara-2025':'nara-2025','mary-ferrell':'ferrell','aarc':'aarc',
                     'smu':'smu','commons-dealey':'commons-dealey','loc-photos':'loc-pictures','ap-images':'ap-images'}.get(k,k)).get('health','unknown'),
                   'automated':False} for k,v in JFK_SPECIALISTS.items() if group[0] in v[3]]
    else:
        selected=_event_priority_sources(event_id)
    return {'event_id':event_id,'collection_id':group[0],'collection_name':group[1],
            'suggested_query':intent,'priority_sources':selected,
            'live_adapters':['loc','commons','internetarchive'],
            'authentication':'All discovered items start unverified; source links are not imported assets.',
            'downloads':0}

# Operational checks: no filesystem paths or credentials returned to the browser.
@app.get('/api/system/status')
def system_status():
    with connect() as c:
        counts={t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('assets','candidates','collection_memberships','scout_runs','spatial_leads')}
    return {'version':app.version,'service':'Visual Archive','port':18904,
      'database':'ready','counts':counts,'default_search':'historical_evidence',
      'atlas':'/api/atlas',
      'default_catalogs':['loc','commons','internetarchive'],
      'excluded_default_catalogs':['aic','cleveland'],
      'original_media_auto_download':False,
      'note':'Running server version, not browser cache or ZIP filename.'}

@app.get('/api/integration/manifest')
def integration_manifest():
    """Read-only capability advertisement; no cross-project write access."""
    return {'schema':'wne.capabilities.v1','app':'visual_archive','version':app.version,
            'base_url':'http://127.0.0.1:18904','capabilities':['investigation_atlas','link_registry','provider_health','per_event_source_routing','event_collections','historical_catalog_search','authenticity_lanes','spatial_records','read_only_dossier_exports'],
            'accepts_automatic_scout_handoff':False,'auto_download_originals':False,
            'notes':'Compatibility contract only; Scout Director handoff requires explicit review and adapter.'}


# v2.4: local-only, read-only integration and integrity endpoints.
@app.get('/health')
def health():
    try:
        with connect() as c: c.execute('SELECT 1').fetchone()
        return {'status':'ok','app_id':'wne-visual-archive','version':app.version}
    except sqlite3.Error:
        raise HTTPException(status_code=503,detail='Database unavailable')

@app.get('/capabilities')
def capabilities():
    return {'schema':'wne.capabilities.v1','app_id':'wne-visual-archive','version':app.version,
      'host':'127.0.0.1','port':18904,'endpoints':{'health':'/health','capabilities':'/capabilities',
      'status':'/api/system/status','events':'/api/events','atlas':'/api/atlas','assets':'/api/assets',
      'link_registry':'/api/link-registry','provider_health':'/api/providers/health',
      'event_sources':'/api/events/{event_id}/sources','dossiers':'/api/dossiers/{event_id}',
      'provenance_audit':'/api/integrity/provenance','local_duplicates':'/api/integrity/duplicates','provenance_summary':'/api/integrity/summary','indexed_duplicates':'/api/integrity/indexed-duplicates'},
      'auto_job_dispatch':False,'automatic_original_download':False,'read_only_integration':True,
      'tls_verification':'always enabled; set WNE_CA_BUNDLE to pin a CA bundle behind an intercepting proxy'}


# ---------------------------------------------------------------------------
# Phase 1: media derivatives, gallery, QC
# ---------------------------------------------------------------------------

@app.get('/api/media/derivatives')
def media_derivatives(limit:int=100, q:str='', qc_state:str='', provider:str=''):
    """List built derivatives with their QC state. Never returns quarantined
    rows unless the caller explicitly asks for them."""
    limit=max(1,min(limit,500))
    sql="SELECT id,collection,record_id,provider,title,source_url,origin_url,media_type,rights,license,status,error,width,height,aspect,bytes,dominant_color,blurhash,phash,dhash,sharpness,qc_state,qc_reasons,qc_checked_at,canonical_id,created_at,fetched_at FROM media_derivatives"
    where=[];params=[]
    if qc_state:
        where.append('qc_state=?');params.append(qc_state)
    if provider:
        where.append('provider=?');params.append(provider)
    if q:
        where.append('(title LIKE ? OR source_url LIKE ? OR record_id LIKE ?)')
        params += ['%'+q+'%','%'+q+'%','%'+q+'%']
    if where: sql+=' WHERE '+' AND '.join(where)
    sql+=' ORDER BY qc_state=\'pass\' DESC, sharpness DESC, created_at DESC LIMIT ?'
    params.append(limit)
    with connect() as c:
        c.row_factory=sqlite3.Row
        rows=c.execute(sql,params).fetchall()
        items=[]
        for r in rows:
            d=dict(r)
            try: d['qc_reasons']=json.loads(d.get('qc_reasons') or '[]')
            except Exception: d['qc_reasons']=[]
            d['files']=[{'width':f['width'],'format':f['format'],'bytes':f['bytes'],
                         'url':'/deriv/%s/%d.%s'%(d['id'],f['width'],f['format'])}
                        for f in MEDIA.files_for(d['id'])]
            items.append(d)
    return {'items':items,'count':len(items),'stats':MEDIA.stats(),'original_downloads':0}

@app.get('/api/media/{derivative_id}/derivative')
def media_derivative(derivative_id:str):
    row=MEDIA.get(derivative_id)
    if not row:
        raise HTTPException(404,'Derivative not found')
    try: row['qc_reasons']=json.loads(row.get('qc_reasons') or '[]')
    except Exception: row['qc_reasons']=[]
    row['files']=[{'width':f['width'],'format':f['format'],'bytes':f['bytes'],
                   'url':'/deriv/%s/%d.%s'%(derivative_id,f['width'],f['format'])}
                  for f in MEDIA.files_for(derivative_id)]
    return {'derivative':row,'original_downloads':0}

@app.get('/api/gallery')
def gallery(cursor:str='', limit:int=48, collection:str='', media_type:str='', qc_state:str='', q:str=''):
    """Keyset-paginated gallery of reviewed, QC-passed derivatives.

    Pagination is strictly keyset based. OFFSET is never used: it degrades
    badly at depth and makes infinite scroll inconsistent."""
    limit=max(1,min(limit,120))
    # A single comparable sort key. Every component is fixed width so plain
    # string comparison is correct, and ORDER BY and the cursor predicate
    # can never drift apart.
    SORT_KEY=("(CASE media_type WHEN 'image' THEN '0' WHEN 'video' THEN '1' ELSE '2' END)"
              " || (CASE qc_state WHEN 'pass' THEN '0' WHEN 'warn' THEN '1'"
              " WHEN 'quarantine' THEN '2' ELSE '3' END)"
              " || printf('%012d', 999999 - CAST(COALESCE(sharpness,0) AS INTEGER))"
              " || printf('%012d', 999999 - COALESCE(width,0))")
    where=["status='ready'"]
    # Photographs lead by default. Video posters belong in their own lane,
    # not in the first thing the operator sees.
    if not media_type:
        where.append("media_type!='video'")
    params=[]
    if collection:
        where.append('collection=?');params.append(collection)
    if media_type:
        if media_type=='photo':
            where.append("media_type!='video'")
        else:
            where.append('media_type=?');params.append(media_type)
    if qc_state:
        where.append('qc_state=?');params.append(qc_state)
    else:
        where.append("qc_state<>'quarantine'")
    if q:
        where.append('(title LIKE ? OR source_url LIKE ?)');params += ['%'+q+'%','%'+q+'%']
    if cursor:
        # The cursor carries the composite sort key of the last row seen.
        try:
            raw=base64.urlsafe_b64decode(cursor.encode()).decode()
            if not raw: raise ValueError('empty cursor')
            where.append("(%s) > (?)" % (SORT_KEY,))
            params.append(raw)
        except Exception:
            raise HTTPException(400,'Bad cursor')
    sql=("SELECT id,collection,record_id,provider,title,source_url,media_type,rights,license,"
         "width,height,aspect,bytes,dominant_color,blurhash,qc_state,qc_reasons,sharpness,created_at,"
         " ("+SORT_KEY+") AS sort_key "
         "FROM media_derivatives WHERE "+' AND '.join(where)+
         " ORDER BY "+SORT_KEY+" LIMIT ?")
    params.append(limit+1)
    with connect() as c:
        c.row_factory=sqlite3.Row
        rows=c.execute(sql,params).fetchall()
    has_more=len(rows)>limit
    rows=rows[:limit]
    items=[]
    for r in rows:
        d=dict(r)
        try: d['qc_reasons']=json.loads(d.get('qc_reasons') or '[]')
        except Exception: d['qc_reasons']=[]
        d['files']=[{'width':f['width'],'format':f['format'],'bytes':f['bytes'],
                     'url':'/deriv/%s/%d.%s'%(d['id'],f['width'],f['format'])}
                    for f in MEDIA.files_for(d['id'])]
        items.append(d)
    next_cursor=''
    if has_more and rows:
        last=rows[-1]
        key=('%s'%(last['sort_key'] if 'sort_key' in last.keys() else ''))
        if not key:
            key=('%s%s%012d%012d'%(
                {'image':'0','video':'1'}.get(last['media_type'],'2'),
                {'pass':'0','warn':'1','quarantine':'2'}.get(last['qc_state'],'3'),
                int(999999-(last['sharpness'] or 0)),int(999999-(last['width'] or 0))))
        next_cursor=base64.urlsafe_b64encode(key.encode()).decode()
    return {'items':items,'next_cursor':next_cursor,'has_more':has_more,'count':len(items),
            'original_downloads':0,'note':'Keyset pagination. Quarantined assets are excluded.'}

@app.get('/api/qc/summary')
def qc_summary():
    stats=MEDIA.stats()
    with connect() as c:
        c.row_factory=sqlite3.Row
        by_provider=[dict(r) for r in c.execute(
            "SELECT provider,qc_state,COUNT(*) n FROM media_derivatives GROUP BY provider,qc_state ORDER BY provider,qc_state")]
        reasons={}
        for r in c.execute("SELECT qc_reasons FROM media_derivatives WHERE qc_state<>'pass'"):
            try: items=json.loads(r['qc_reasons'] or '[]')
            except Exception: items=[]
            for item in items:
                key=item.split(':')[0]
                reasons[key]=reasons.get(key,0)+1
    return {'stats':stats,'by_provider':by_provider,'reasons':reasons,
            'rules':{'min_edge':mediapipe.MIN_EDGE,'min_megapixels':mediapipe.MIN_MEGAPIXELS,
                     'max_derivative_bytes':mediapipe.MAX_DERIVATIVE_BYTES,
                     'near_duplicate_distance':mediapipe.NEAR_DUPLICATE_DISTANCE},
            'original_downloads':0}

@app.get('/api/qc/duplicates')
def qc_duplicates(threshold:int=mediapipe.NEAR_DUPLICATE_DISTANCE):
    """Near-duplicate groups, computed by perceptual hash over built derivatives."""
    with connect() as c:
        c.row_factory=sqlite3.Row
        rows=c.execute("SELECT id,record_id,provider,title,phash,dhash,qc_state FROM media_derivatives "
                       "WHERE phash!='' AND status='ready' ORDER BY created_at").fetchall()
    try:
        import imagehash
    except Exception:
        raise HTTPException(503,'imagehash not installed')
    groups=[]
    used=set()
    for a in rows:
        if a['id'] in used: continue
        try: ha=imagehash.hex_to_hash(a['phash'])
        except Exception: continue
        members=[{'id':a['id'],'record_id':a['record_id'],'provider':a['provider'],'title':a['title'],'qc_state':a['qc_state']}]
        for b in rows:
            if b['id']==a['id'] or b['id'] in used: continue
            try: hb=imagehash.hex_to_hash(b['phash'])
            except Exception: continue
            dist=ha-hb
            if dist>threshold: continue
            if a['dhash'] and b['dhash']:
                try:
                    if (imagehash.hex_to_hash(a['dhash'])-imagehash.hex_to_hash(b['dhash']))>threshold: continue
                except Exception: pass
            members.append({'id':b['id'],'record_id':b['record_id'],'provider':b['provider'],
                            'title':b['title'],'qc_state':b['qc_state'],'distance':dist})
            used.add(b['id'])
        if len(members)>1:
            used.add(a['id'])
            groups.append({'members':members,'count':len(members)})
    return {'groups':groups,'count':len(groups),'threshold':threshold,
            'note':'Perceptual similarity is not proof of common origin or authenticity. Nothing is deleted; near-duplicates are grouped for review.',
            'original_downloads':0}

@app.get('/api/integrity/provenance')
def provenance_integrity(limit:int=200):
    limit=max(1,min(limit,1000))
    with connect() as c:
        rows=[dict(r) for r in c.execute('SELECT id,event_id,filename,source_name,source_url,creator,captured_at,rights,license,authenticity_lane,authenticity_basis,file_path FROM assets ORDER BY created_at DESC LIMIT ?', (limit,))]
        total=c.execute('SELECT COUNT(*) FROM assets').fetchone()[0]
    issues=[]
    for r in rows:
        missing=[k for k in ('source_name','source_url','captured_at','rights') if not r.get(k) or (k=='rights' and r[k]=='unknown')]
        if r.get('authenticity_lane')=='archive' and not r.get('authenticity_basis'): missing.append('authenticity_basis')
        if r.get('file_path') and not Path(r['file_path']).is_file(): missing.append('original_file_missing')
        if missing: issues.append({'asset_id':r['id'],'event_id':r['event_id'],'missing':missing})
    return {'total_assets':total,'inspected':len(rows),'flagged':len(issues),'issues':issues,'read_only':True}

def _image_dhash(path):
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im).convert('L').resize((9,8))
        pixels=list(im.getdata())
    bits=0
    for y in range(8):
        for x in range(8): bits=(bits<<1)|int(pixels[y*9+x]>pixels[y*9+x+1])
    return bits

@app.get('/api/integrity/duplicates')
def local_image_duplicates(limit:int=150,threshold:int=6):
    limit=max(1,min(limit,500));threshold=max(0,min(threshold,16))
    with connect() as c:
        rows=[dict(r) for r in c.execute("SELECT id,filename,file_path,event_id,authenticity_lane FROM assets WHERE media_type='image' ORDER BY created_at DESC LIMIT ?",(limit,))]
    hashes=[];skipped=[]
    for r in rows:
        path=Path(r['file_path']) if r.get('file_path') else None
        if not path or not path.is_file(): skipped.append(r['id']);continue
        try: hashes.append((r,_image_dhash(path)))
        except (OSError,ValueError): skipped.append(r['id'])
    pairs=[]
    for i,(a,ah) in enumerate(hashes):
        for b,bh in hashes[i+1:]:
            distance=(ah^bh).bit_count()
            if distance<=threshold:
                pairs.append({'asset_id_a':a['id'],'asset_id_b':b['id'],'hamming_distance':distance,'review_required':True})
    pairs.sort(key=lambda p:p['hamming_distance'])
    return {'inspected':len(hashes),'skipped_asset_ids':skipped,'threshold':threshold,'pairs':pairs[:250],
      'pair_results_truncated':len(pairs)>250,'read_only':True,
      'note':'Perceptual similarity is not proof of common origin or authenticity.'}


# v2.5 optional local dHash cache. The original media is NEVER changed.
def init_visual_hash_cache():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS visual_hash_cache (asset_id TEXT PRIMARY KEY, path TEXT NOT NULL, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, dhash TEXT NOT NULL, indexed_at TEXT NOT NULL)")
init_visual_hash_cache()

@app.get('/api/integrity/summary')
def integrity_summary():
    """Complete DB-wide metadata audit without reading image bytes."""
    with connect() as c:
        rows=c.execute('SELECT id,event_id,source_name,source_url,captured_at,rights,authenticity_lane,authenticity_basis,file_path FROM assets').fetchall()
    counts={};by_event={};missing_files=0
    for r in rows:
        event=r['event_id'] or 'unassigned';by_event[event]=by_event.get(event,0)+1
        for field in ('source_name','source_url','captured_at','rights'):
            if not r[field] or (field=='rights' and r[field]=='unknown'):
                counts[field]=counts.get(field,0)+1
        if r['authenticity_lane']=='archive' and not r['authenticity_basis']:
            counts['authenticity_basis']=counts.get('authenticity_basis',0)+1
        if r['file_path'] and not Path(r['file_path']).is_file(): missing_files+=1
    return {'total_assets':len(rows),'missing_metadata_counts':counts,'missing_local_originals':missing_files,'assets_by_event':by_event,'read_only':True}

@app.post('/api/integrity/reindex-local')
def reindex_local(limit:int=250):
    """Explicit user-triggered cache rebuild; reads originals, writes only hash cache."""
    limit=max(1,min(limit,1000))
    with connect() as c:
        rows=c.execute("SELECT id,file_path FROM assets WHERE media_type='image' AND file_path IS NOT NULL ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
    indexed=0;unchanged=0;skipped=[]
    for r in rows:
        path=Path(r['file_path'])
        try:
            if not path.is_file(): skipped.append(r['id']);continue
            st=path.stat()
            with connect() as c:
                existing=c.execute('SELECT path,size,mtime_ns FROM visual_hash_cache WHERE asset_id=?',(r['id'],)).fetchone()
            if existing and existing['path']==str(path) and existing['size']==st.st_size and existing['mtime_ns']==st.st_mtime_ns:
                unchanged+=1;continue
            h=f'{_image_dhash(path):016x}'
            with connect() as c:
                c.execute('INSERT OR REPLACE INTO visual_hash_cache(asset_id,path,size,mtime_ns,dhash,indexed_at) VALUES (?,?,?,?,?,?)',(r['id'],str(path),st.st_size,st.st_mtime_ns,h,now()))
            indexed+=1
        except (OSError,ValueError): skipped.append(r['id'])
    return {'indexed':indexed,'unchanged':unchanged,'skipped_asset_ids':skipped,'inspected':len(rows),'cache_only':True}

@app.get('/api/integrity/indexed-duplicates')
def indexed_duplicates(limit:int=500,threshold:int=6):
    limit=max(1,min(limit,2000));threshold=max(0,min(threshold,16))
    with connect() as c:
        rows=c.execute('SELECT h.asset_id,h.dhash,a.event_id FROM visual_hash_cache h JOIN assets a ON a.id=h.asset_id ORDER BY h.indexed_at DESC LIMIT ?',(limit,)).fetchall()
    pairs=[]
    for i,a in enumerate(rows):
        for b in rows[i+1:]:
            distance=(int(a['dhash'],16)^int(b['dhash'],16)).bit_count()
            if distance<=threshold:
                pairs.append({'asset_id_a':a['asset_id'],'asset_id_b':b['asset_id'],'hamming_distance':distance,'review_required':True})
    pairs.sort(key=lambda p:p['hamming_distance'])
    return {'indexed_assets_considered':len(rows),'threshold':threshold,'pairs':pairs[:250],
      'pair_results_truncated':len(pairs)>250,'read_only':True,'cache_may_be_stale':True,
      'note':'Similarity is a research lead, not evidence of authenticity. Reindex after changing local originals.'}

# v2.7 rights-aware thumbnail cache. Thumbnails are derivatives: they are generated/served
# only when the asset rights permit derivative previews. Original media is never changed.
THUMBNAIL_CACHE_SECONDS = CATALOG_CACHE_SECONDS
THUMBNAIL_CACHE_DIR = THUMBS
RIGHTS_ALLOW_THUMBNAIL_CACHE = {'public-domain', 'cc-by', 'cc-by-sa', 'permission', 'unknown'}

def rights_allow_thumbnail(rights):
    return str(rights or '').strip().lower() in RIGHTS_ALLOW_THUMBNAIL_CACHE

def init_thumbnail_cache():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS thumbnail_cache (
            asset_id TEXT PRIMARY KEY,
            rights TEXT NOT NULL,
            path TEXT,
            width INTEGER,
            height INTEGER,
            cached_at TEXT NOT NULL,
            status TEXT NOT NULL
        )""")
init_thumbnail_cache()

def _thumbnail_cache_rebuild(limit=250):
    limit = max(1, min(limit, 1000))
    with connect() as c:
        rows = c.execute("SELECT id,file_path,rights,media_type FROM assets WHERE media_type='image' AND file_path IS NOT NULL ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    cached = 0
    blocked = 0
    skipped = []
    for r in rows:
        asset_id = r['id']
        rights = r['rights']
        path = Path(r['file_path'])
        if not rights_allow_thumbnail(rights):
            blocked += 1
            with connect() as c:
                c.execute("DELETE FROM thumbnail_cache WHERE asset_id=?", (asset_id,))
                c.execute("UPDATE assets SET thumbnail=NULL WHERE id=?", (asset_id,))
            continue
        try:
            if not path.is_file():
                skipped.append(asset_id)
                continue
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im)
                width, height = im.size
                digest = hashlib.sha256(path.read_bytes()).hexdigest() if False else None
            # Reuse existing digest-based thumbnail name when possible.
            thumb_name = None
            with connect() as c:
                existing = c.execute("SELECT thumbnail FROM assets WHERE id=?", (asset_id,)).fetchone()
            if existing and existing['thumbnail']:
                thumb_name = Path(existing['thumbnail']).name
            if not thumb_name:
                thumb_name = hashlib.sha256(str(path).encode()).hexdigest() + '.jpg'
            thumb_path = THUMBS / thumb_name
            if not thumb_path.exists():
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail((640, 480))
                    im.save(thumb_path, quality=82)
            thumb_url = '/api/thumb/' + thumb_name
            with connect() as c:
                c.execute("""INSERT OR REPLACE INTO thumbnail_cache(asset_id,rights,path,width,height,cached_at,status)
                    VALUES(?,?,?,?,?,?,?)""", (asset_id, rights, str(thumb_path), width, height, now(), 'cached'))
                c.execute("UPDATE assets SET thumbnail=?,width=?,height=? WHERE id=?", (thumb_url, width, height, asset_id))
            cached += 1
        except (OSError, ValueError):
            skipped.append(asset_id)
    return {'cached': cached, 'rights_blocked': blocked, 'skipped_asset_ids': skipped,
            'inspected': len(rows), 'rights_aware': True, 'cache_only': True,
            'note': 'Thumbnails are derivative previews; restricted-rights assets are excluded.'}

@app.get('/api/integrity/thumbnail-cache')
@app.get('/api/thumbnail-cache')
@app.get('/api/thumbnails/cache')
@app.get('/api/thumb-cache')
@app.get('/api/cache/thumbnails')
def thumbnail_cache_status(limit: int = 100):
    limit = max(1, min(limit, 1000))
    with connect() as c:
        cached = c.execute("SELECT COUNT(*) FROM thumbnail_cache").fetchone()[0]
        blocked = c.execute("SELECT COUNT(*) FROM assets WHERE media_type='image' AND lower(rights) NOT IN ('public-domain','cc-by','cc-by-sa','permission','unknown')").fetchone()[0]
        rows = [dict(r) for r in c.execute("SELECT asset_id,rights,path,width,height,cached_at,status FROM thumbnail_cache ORDER BY cached_at DESC LIMIT ?", (limit,))]
    return {'cached_thumbnails': cached, 'rights_blocked_assets': blocked, 'items': rows,
            'cache_dir': str(THUMBNAIL_CACHE_DIR), 'read_only': True, 'rights_aware': True}

@app.post('/api/integrity/thumbnail-cache')
@app.post('/api/integrity/thumbnail-cache/rebuild')
@app.post('/api/thumbnail-cache')
@app.post('/api/thumbnail-cache/rebuild')
@app.post('/api/thumbnails/cache')
@app.post('/api/thumbnails/cache/rebuild')
@app.post('/api/thumb-cache')
@app.post('/api/thumb-cache/rebuild')
@app.post('/api/cache/thumbnails')
@app.post('/api/cache/thumbnails/rebuild')
def thumbnail_cache_rebuild(limit: int = 250):
    return _thumbnail_cache_rebuild(limit)


# v2.6: curated institutional research links, not claimed live ingestion integrations.
JFK_RESEARCH_SOURCES = [
 ('JFK Presidential Library','https://www.jfklibrary.org/','Official Kennedy presidency and White House photography','public catalog'),
 ('Mary Ferrell Foundation','https://www.maryferrell.org/','JFK investigative documents and exhibits','mixed access'),
 ('History Matters','https://www.history-matters.com/','Commission exhibits and historical research','public browsing'),
 ('Assassination Archives and Research Center','https://www.aarclibrary.org/','Investigative reference collections','public browsing'),
 ('University of North Texas','https://texashistory.unt.edu/','Dallas and Texas archival photography','public browsing'),
 ('Digital Commonwealth','https://www.digitalcommonwealth.org/','Kennedy-era historical photography','public browsing'),
 ('SMU Digital Collections','https://www.smu.edu/libraries/digitalcollections','Historic Dallas architecture and streets','public browsing'),
 ('Flickr Commons','https://www.flickr.com/commons','Institutional historical photography','rights vary'),
 ('Wikimedia Commons — Dealey Plaza','https://commons.wikimedia.org/wiki/Category:Dealey_Plaza','Modern and historical Dealey Plaza imagery','file-specific license'),
 ('Library of Congress','https://www.loc.gov/photos/','Historical and editorial photography','rights vary'),
 ('Getty Images','https://www.gettyimages.com/','Licensed editorial photography','licensed'),
 ('AP Images','https://www.apimages.com/','Licensed news photography','licensed'),
 ('National Archives — JFK','https://www.archives.gov/research/jfk','Commission, agency and investigation records','public catalog'),
 ('Sixth Floor Museum','https://www.jfk.org/','Eyewitness and Dallas photographic collections','rights vary'),
]

@app.get('/api/jfk/source-guide')
def jfk_source_guide():
    return {'sources':[{'name':n,'url':u,'focus':f,'access':access,'live_adapter':n in ('Library of Congress','Wikimedia Commons — Dealey Plaza')} for n,u,f,access in JFK_RESEARCH_SOURCES],
            'notice':'Catalog links only unless an existing adapter is explicitly marked. Rights must be checked per image.'}


# ---- Image Desk (Phase 3) ----------------------------------------------------
# Every operation reads a source image and writes a NEW derivative into
# data/display_variants. The source file is hashed before and after each run and
# is never written to. Recipes are stored so a derivative can be reproduced.
DESK_SOURCE_ROOTS = ('static/gallery/', 'data/derivatives/')
deskmod.ensure_schema(DB)

def _desk_source_path(source):
    rel = (source or '').replace('\\', '/').lstrip('/')
    if '..' in rel.split('/') or not any(rel.startswith(p) for p in DESK_SOURCE_ROOTS):
        raise HTTPException(400, 'Source must be a gallery or cached derivative image')
    p = (ROOT / rel).resolve()
    try:
        p.relative_to(ROOT.resolve())
    except ValueError:
        raise HTTPException(400, 'Invalid path')
    if not p.is_file():
        raise HTTPException(404, 'Source image not found')
    if p.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
        raise HTTPException(400, 'Unsupported source file type')
    return p, rel

def _desk_source_url(rel):
    rel = rel.replace('\\', '/')
    if rel.startswith('static/'):
        return '/' + rel
    if rel.startswith('data/derivatives/'):
        return '/deriv/' + rel[len('data/derivatives/'):]
    return '/' + rel

_DESK_SOURCE_CACHE = {}

def _desk_sources(q='', event='', limit=300):
    out = []
    seen = set()
    lp = ROOT / 'static' / 'gallery' / 'local_picks.json'
    try:
        picks = json.loads(lp.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        picks = {}
    for ev, items in (picks or {}).items():
        if event and ev != event:
            continue
        for it in items or []:
            full = (it.get('full') or it.get('thumb') or '').lstrip('/')
            if not full:
                continue
            if full in seen:
                continue
            seen.add(full)
            title = it.get('caption') or 'Untitled'
            if q and q.lower() not in (title + ' ' + ev).lower():
                continue
            out.append({'id': hashlib.sha1(full.encode()).hexdigest()[:16], 'source': full,
                        'source_url': '/' + full, 'title': title, 'event': ev,
                        'width': it.get('width'), 'height': it.get('height'),
                        'kind': 'gallery', 'rights': it.get('rights') or 'unknown'})
    try:
        with connect() as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("""SELECT id, collection, title, width, height, rights, qc_state
                                  FROM media_derivatives
                                  WHERE status='ready' AND media_type='image'
                                    AND qc_state IN ('pass','warn') AND collection IS NOT NULL
                                  ORDER BY sharpness DESC LIMIT 500""").fetchall()
            ids = [r['id'] for r in rows]
            files = {}
            if ids:
                for f in con.execute("SELECT derivative_id, width, path FROM media_derivative_files WHERE derivative_id IN (%s)"
                                     % ','.join('?' * len(ids)), ids).fetchall():
                    files.setdefault(f['derivative_id'], []).append((f['width'] or 0, f['path'] or ''))
    except sqlite3.Error:
        rows, files = [], {}
    for r in rows:
        ev = (r['collection'] or '').split('/')[0]
        if event and ev != event:
            continue
        title = r['title'] or 'Untitled'
        if q and q.lower() not in (title + ' ' + ev).lower():
            continue
        opts = files.get(r['id']) or []
        if not opts:
            continue
        w, pth = sorted(opts)[-1] if False else sorted(opts, key=lambda x: abs(x[0] - 960))[0]
        pth = (pth or '').replace('\\', '/')
        if pth.startswith('data/derivatives/'):
            src = pth
        else:
            src = 'data/derivatives/%s/%d.webp' % (r['id'], w)
        if src in seen or not (ROOT / src).is_file():
            continue
        seen.add(src)
        out.append({'id': hashlib.sha1(src.encode()).hexdigest()[:16], 'source': src,
                    'source_url': _desk_source_url(src), 'title': title, 'event': ev,
                    'width': r['width'], 'height': r['height'], 'kind': 'derivative',
                    'rights': r['rights'] or 'unknown'})
    return out[:max(1, min(limit, 600))]

@app.get('/api/desk/catalog')
def desk_catalog():
    return {'ops': deskmod.OPS, 'presets': deskmod.PRESETS, 'categories': deskmod.CATEGORIES,
            'notice': deskmod.TREATMENT_NOTICE,
            'note': 'Every operation writes a new derivative. The source image is never modified.'}

@app.get('/api/desk/sources')
def desk_sources(q:str='', event:str='', limit:int=300):
    items = _desk_sources(q, event, limit)
    return {'sources': items, 'count': len(items)}

class DeskDerive(BaseModel):
    source: str
    recipe: dict = {}
    label: str = ''
    category: str = 'evidence'
    treatment: str = 'custom'
    rights: str = 'unknown'
    note: str = ''

@app.post('/api/desk/derive')
def desk_derive(req:DeskDerive):
    p, rel = _desk_source_path(req.source)
    if req.category not in deskmod.CATEGORIES:
        raise HTTPException(400, 'Unknown category')
    recipe = {k: v for k, v in (req.recipe or {}).items() if k in {o['key'] for o in deskmod.OPS} | {'crop', 'flip'}}
    res = deskmod.derive(p, recipe, DESK_OUT, treatment=req.treatment or 'custom', label=req.label)
    if not res.get('source_unchanged'):
        raise HTTPException(500, 'Source file changed during processing')
    did = uuid.uuid4().hex
    label = (req.label or '').strip() or ('%s - %s' % (req.treatment or 'custom', deskmod.TREATMENT_NOTICE))
    with connect() as con:
        con.execute("""INSERT INTO image_desk(id,source_kind,source_id,source_path,source_sha256,
                        treatment,recipe,label,category,rights,authenticity_lane,output_path,output_sha256,
                        width,height,source_unchanged,note,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (did, 'gallery' if rel.startswith('static/gallery/') else 'derivative',
                     os.path.basename(rel), rel, res['source_sha256_before'], res['treatment'],
                     res['recipe'], label[:300], req.category, req.rights or 'unknown', 'recreation',
                     res['output_path'], res['output_sha256'], res['width'], res['height'], 1,
                     (req.note or '')[:500], now()))
    return {'id': did, 'url': '/desk/' + res['output_path'], 'width': res['width'], 'height': res['height'],
            'label': label, 'recipe': json.loads(res['recipe']), 'source_unchanged': True,
            'source_sha256': res['source_sha256_before'], 'output_sha256': res['output_sha256'],
            'notice': deskmod.TREATMENT_NOTICE}

@app.get('/api/desk/derivatives')
def desk_derivatives(source:str='', limit:int=100):
    limit = max(1, min(limit, 300))
    with connect() as con:
        con.row_factory = sqlite3.Row
        if source:
            rows = con.execute('SELECT * FROM image_desk WHERE source_path=? ORDER BY created_at DESC LIMIT ?',
                               (source, limit)).fetchall()
        else:
            rows = con.execute('SELECT * FROM image_desk ORDER BY created_at DESC LIMIT ?', (limit,)).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d['url'] = '/desk/' + (d.get('output_path') or '')
        d['source_url'] = _desk_source_url(d.get('source_path') or '')
        try:
            d['recipe'] = json.loads(d.get('recipe') or '{}')
        except Exception:
            d['recipe'] = {}
        items.append(d)
    return {'derivatives': items, 'count': len(items)}

@app.get('/api/desk/derivative/{did}')
def desk_derivative(did:str):
    with connect() as con:
        con.row_factory = sqlite3.Row
        r = con.execute('SELECT * FROM image_desk WHERE id=?', (did,)).fetchone()
    if not r:
        raise HTTPException(404, 'Derivative not found')
    d = dict(r)
    d['url'] = '/desk/' + (d.get('output_path') or '')
    d['source_url'] = _desk_source_url(d.get('source_path') or '')
    try:
        d['recipe'] = json.loads(d.get('recipe') or '{}')
    except Exception:
        d['recipe'] = {}
    return d

@app.delete('/api/desk/derivative/{did}')
def desk_derivative_delete(did:str):
    with connect() as con:
        r = con.execute('SELECT output_path FROM image_desk WHERE id=?', (did,)).fetchone()
        if not r:
            raise HTTPException(404, 'Derivative not found')
        con.execute('DELETE FROM image_desk WHERE id=?', (did,))
    try:
        (DESK_OUT / (r['output_path'] or '')).unlink()
    except OSError:
        pass
    return {'deleted': True, 'id': did, 'note': 'Only the derivative was removed; the source is untouched.'}


# ============================================================================
# Phase 2/4/5: processing jobs, contact sheets, readiness, OCR, video
# ============================================================================
import jobs as jobsmod
import processing as procmod
import video as videomod

jobsmod.ensure_schema(DB)
videomod.ensure_schema(DB)
CONTACT_DIR = DATA / 'contact_sheets'; CONTACT_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_OUT = DATA / 'video'; VIDEO_OUT.mkdir(parents=True, exist_ok=True)
app.mount('/sheets', StaticFiles(directory=CONTACT_DIR), name='sheets')
app.mount('/video', StaticFiles(directory=VIDEO_OUT), name='video')

with connect() as _c:
    _c.executescript('''
    CREATE TABLE IF NOT EXISTS contact_sheets(
      id TEXT PRIMARY KEY, event_id TEXT, title TEXT, path TEXT,
      count INTEGER, width INTEGER, height INTEGER, items_json TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS ocr_results(
      id TEXT PRIMARY KEY, source_path TEXT NOT NULL, source_sha256 TEXT NOT NULL,
      engine TEXT, lang TEXT, text TEXT, chars INTEGER, created_at TEXT,
      UNIQUE(source_path, source_sha256));
    ''')

SOURCE_ROOTS = ('static/gallery/', 'data/derivatives/', 'data/display_variants/', 'data/originals/')

def _source_file(rel):
    rel = (rel or '').replace('\\', '/').lstrip('/')
    if '..' in rel.split('/') or not any(rel.startswith(p) for p in SOURCE_ROOTS):
        raise HTTPException(400, 'Source must be a gallery image or derivative under the archive')
    if rel.startswith('static/'):
        base, sub = ROOT, rel
    else:
        base, sub = DATA, rel[len('data/'):]
    p = (base / sub).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        raise HTTPException(400, 'Invalid path')
    if not p.is_file():
        raise HTTPException(404, 'Source file not found')
    return p, rel

def _url_file(url):
    """Map a served image URL back to the file on disk (or None)."""
    url = (url or '').split('?')[0]
    if url.startswith('/static/'):
        base, rel = ROOT, url.lstrip('/')
    elif url.startswith('/deriv/'):
        base, rel = DATA, 'derivatives/' + url[len('/deriv/'):]
    elif url.startswith('/desk/'):
        base, rel = DATA, 'display_variants/' + url[len('/desk/'):]
    else:
        return None
    p = (base / rel).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        return None
    return p if p.is_file() else None

# ---- job handlers -----------------------------------------------------------

def _job_contact_sheet(payload, progress):
    event_id = str(payload.get('event_id') or '')
    meta = _gallery_meta(event_id)
    if not meta:
        raise ValueError('Unknown event: %s' % event_id)
    data = _gallery_load()
    photos = sorted(data.get(event_id) or [], key=lambda i: -(i.get('megapixels') or 0))
    max_photos = max(1, min(int(payload.get('max_photos') or 24), 60))
    photos = photos[:max_photos]
    items = []
    for ph in photos:
        f = _url_file(ph.get('thumb')) or _url_file(ph.get('full'))
        if f:
            items.append({'file': f, 'caption': ph.get('caption') or ''})
    if not items:
        raise ValueError('No images available for this event')
    progress(0.15)
    cid = uuid.uuid4().hex[:16]
    title = payload.get('title') or (meta['name'] + ' - Contact Sheet')
    subtitle = payload.get('subtitle') or 'Curated picks and quality-gated catalogue derivatives'
    filename = '%s-%s.jpg' % (event_id, cid)
    footer = 'WNE Visual Archive - %s - %d images - %s' % (meta['name'], len(items), now()[:10])
    res = procmod.build_contact_sheet(items, CONTACT_DIR / filename, title=title, subtitle=subtitle,
                                      footer=footer, columns=payload.get('columns') or 4,
                                      cell=payload.get('cell') or 340, max_photos=max_photos)
    progress(0.95)
    with connect() as c:
        c.execute("INSERT INTO contact_sheets(id,event_id,title,path,count,width,height,items_json,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                  (cid, event_id, title, filename, res['count'], res['width'], res['height'],
                   json.dumps(res['captions']), now()))
    return {'id': cid, 'event_id': event_id, 'title': title, 'url': '/sheets/' + filename,
            'count': res['count'], 'width': res['width'], 'height': res['height']}

def _job_ocr(payload, progress):
    p, rel = _source_file(payload.get('source') or '')
    lang = (payload.get('lang') or 'eng').strip() or 'eng'
    progress(0.1)
    res = procmod.ocr_image(p, lang=lang)
    if not res.get('ok'):
        raise RuntimeError(res.get('error') or 'OCR failed')
    progress(0.9)
    sha = videomod.sha256_file(p)
    oid = uuid.uuid4().hex[:16]
    with connect() as c:
        old = c.execute('SELECT id FROM ocr_results WHERE source_path=? AND source_sha256=?', (rel, sha)).fetchone()
        if old:
            oid = old['id']
            c.execute('UPDATE ocr_results SET engine=?, lang=?, text=?, chars=?, created_at=? WHERE id=?',
                      (res['engine'], lang, res['text'], res['chars'], now(), oid))
        else:
            c.execute('INSERT INTO ocr_results(id,source_path,source_sha256,engine,lang,text,chars,created_at) VALUES(?,?,?,?,?,?,?,?)',
                      (oid, rel, sha, res['engine'], lang, res['text'], res['chars'], now()))
    return {'id': oid, 'source': rel, 'chars': res['chars'], 'engine': res['engine'],
            'preview': res['text'][:300]}

def _job_video_probe(payload, progress):
    roots = videomod.source_roots(ROOT, DATA)
    p = videomod.resolve_video_path(payload.get('path') or '', roots)
    progress(0.1)
    ok, data, err = videomod.probe_video(p)
    if not ok:
        raise RuntimeError('ffprobe: ' + (err or 'failed'))
    s = videomod.summarize_probe(data)
    progress(0.5)
    sha = payload.get('sha256') or videomod.sha256_file(p)
    vid = uuid.uuid4().hex[:16]
    event_id = payload.get('event_id') or 'jfk'
    title = (payload.get('title') or p.name)[:300]
    rights = payload.get('rights') or 'unknown'
    with connect() as c:
        row = c.execute('SELECT id FROM videos WHERE source_path=?', (str(p),)).fetchone()
        if row:
            vid = row['id']
            c.execute("""UPDATE videos SET event_id=?, title=?, source_sha256=?, bytes=?, duration_s=?,
                         width=?, height=?, fps=?, video_codec=?, audio_codec=?, probe_json=?,
                         rights=COALESCE(NULLIF(?,''),rights), updated_at=? WHERE id=?""",
                      (event_id, title, sha, s['bytes'], s['duration_s'], s['width'], s['height'], s['fps'],
                       s['video_codec'], s['audio_codec'], json.dumps(data), rights, now(), vid))
        else:
            c.execute("""INSERT INTO videos(id,event_id,title,source_path,source_sha256,bytes,duration_s,
                         width,height,fps,video_codec,audio_codec,probe_json,rights,authenticity_lane,status,
                         created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (vid, event_id, title, str(p), sha, s['bytes'], s['duration_s'], s['width'], s['height'],
                       s['fps'], s['video_codec'], s['audio_codec'], json.dumps(data), rights,
                       'unverified', 'probed', now(), now()))
    progress(0.9)
    return {'video_id': vid, 'title': title, 'source_path': str(p), 'sha256': sha,
            'duration_s': s['duration_s'], 'width': s['width'], 'height': s['height'], 'fps': s['fps'],
            'video_codec': s['video_codec'], 'audio_codec': s['audio_codec'], 'bytes': s['bytes'],
            'has_audio': s['has_audio']}

def _job_video_keyframes(payload, progress):
    vid = payload.get('video_id') or ''
    with connect() as c:
        row = c.execute('SELECT * FROM videos WHERE id=?', (vid,)).fetchone()
    if not row:
        raise ValueError('Unknown video: %s' % vid)
    src = Path(row['source_path'])
    if not src.is_file():
        raise ValueError('Source video file is not available: ' + str(src))
    out_dir = VIDEO_OUT / vid
    progress(0.05)
    interval = float(payload.get('interval') if payload.get('interval') is not None else 10.0)
    thr = float(payload.get('scene_threshold') if payload.get('scene_threshold') is not None else 0.30)
    kw = int(payload.get('width') or 640)
    res = videomod.extract_keyframes(src, out_dir, interval=interval, scene_threshold=thr, width=kw)
    if not res['keyframes']:
        raise RuntimeError('No keyframes extracted: ' + (res.get('error') or 'unknown error'))
    progress(0.8)
    with connect() as c:
        c.execute('DELETE FROM video_keyframes WHERE video_id=?', (vid,))
        for f in res['keyframes']:
            fpath = Path(f['file'])
            try:
                with Image.open(fpath) as im:
                    fw, fh = im.size
            except Exception:
                fw, fh = None, None
            c.execute("""INSERT INTO video_keyframes(id,video_id,timestamp_s,kind,path,width,height,sha256,scene_score,created_at)
                         VALUES(?,?,?,?,?,?,?,?,?,?)""",
                      (uuid.uuid4().hex[:16], vid, f['timestamp_s'], f['kind'], vid + '/' + fpath.name,
                       fw, fh, videomod.sha256_file(fpath), f.get('scene_score') or 0, now()))
        c.execute("UPDATE videos SET status='keyframes_ready', updated_at=? WHERE id=?", (now(), vid))
    progress(1.0)
    return {'video_id': vid, 'count': len(res['keyframes']), 'error': res.get('error') or ''}

JOB_HANDLERS = {
    'contact_sheet': _job_contact_sheet,
    'ocr': _job_ocr,
    'video_probe': _job_video_probe,
    'video_keyframes': _job_video_keyframes,
}

@app.on_event('startup')
def _start_job_worker():
    if os.environ.get('WNE_DISABLE_JOB_WORKER') == '1':
        return
    jobsmod.start_worker(DB, JOB_HANDLERS, interval=1.5)

@app.on_event('shutdown')
def _stop_job_worker():
    jobsmod.stop_worker()

class JobRequest(BaseModel):
    kind: str
    payload: dict = {}

@app.get('/api/jobs/kinds')
def job_kinds():
    return {'kinds': [
        {'kind': 'contact_sheet', 'description': 'Render a contact sheet from an event gallery'},
        {'kind': 'ocr', 'description': 'OCR a gallery or derivative image with Tesseract'},
        {'kind': 'video_probe', 'description': 'Probe a source video with ffprobe and register it'},
        {'kind': 'video_keyframes', 'description': 'Extract interval and scene-change keyframes with ffmpeg'},
        {'kind': 'commons_harvest', 'description': 'Download Commons category thumbnails into gated gallery derivatives'},
      ], 'ffmpeg': videomod.ffmpeg_available(), 'tesseract': procmod.tesseract_available()}

@app.get('/api/jobs')
def job_list(status:str='', kind:str='', limit:int=50):
    return {'jobs': jobsmod.list_jobs(DB, status or None, kind or None, limit), 'counts': jobsmod.counts(DB)}

@app.post('/api/jobs')
def job_create(req: JobRequest, run_now: int = 0):
    if req.kind not in JOB_HANDLERS:
        raise HTTPException(400, 'Unknown job kind: ' + req.kind)
    jid = jobsmod.enqueue(DB, req.kind, req.payload or {})
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    return jobsmod.get(DB, jid)

@app.get('/api/jobs/{jid}')
def job_get(jid:str):
    job = jobsmod.get(DB, jid)
    if not job:
        raise HTTPException(404, 'Unknown job')
    return job

# ---- contact sheets ---------------------------------------------------------

class ContactSheetRequest(BaseModel):
    event_id: str
    title: str = ''
    subtitle: str = ''
    columns: int = 4
    cell: int = 340
    max_photos: int = 24

@app.post('/api/contact-sheets')
def contact_sheet_create(req: ContactSheetRequest, run_now: int = 1):
    if not _gallery_meta(req.event_id):
        raise HTTPException(404, 'Unknown event')
    jid = jobsmod.enqueue(DB, 'contact_sheet', req.model_dump())
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    job = jobsmod.get(DB, jid)
    if job and job.get('status') == 'failed':
        raise HTTPException(500, job.get('error') or 'Contact sheet failed')
    return {'job': job, 'result': (job or {}).get('result')}

@app.get('/api/contact-sheets')
def contact_sheet_list(event_id:str='', limit:int=30):
    limit = max(1, min(limit, 100))
    with connect() as c:
        if event_id:
            rows = c.execute('SELECT * FROM contact_sheets WHERE event_id=? ORDER BY created_at DESC LIMIT ?', (event_id, limit)).fetchall()
        else:
            rows = c.execute('SELECT * FROM contact_sheets ORDER BY created_at DESC LIMIT ?', (limit,)).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d['url'] = '/sheets/' + (d.get('path') or '')
        items.append(d)
    return {'sheets': items, 'count': len(items)}

@app.get('/api/contact-sheets/{cid}')
def contact_sheet_get(cid:str):
    with connect() as c:
        row = c.execute('SELECT * FROM contact_sheets WHERE id=?', (cid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Unknown contact sheet')
    d = dict(row); d['url'] = '/sheets/' + (d.get('path') or '')
    try:
        d['captions'] = json.loads(d.pop('items_json') or '[]')
    except ValueError:
        d['captions'] = []
    return d

@app.delete('/api/contact-sheets/{cid}')
def contact_sheet_delete(cid:str):
    with connect() as c:
        row = c.execute('SELECT path FROM contact_sheets WHERE id=?', (cid,)).fetchone()
        if not row:
            raise HTTPException(404, 'Unknown contact sheet')
        c.execute('DELETE FROM contact_sheets WHERE id=?', (cid,))
    try:
        (CONTACT_DIR / (row['path'] or '')).unlink()
    except OSError:
        pass
    return {'deleted': True, 'id': cid}

# ---- OCR --------------------------------------------------------------------

class OcrRequest(BaseModel):
    source: str
    lang: str = 'eng'

@app.post('/api/ocr')
def ocr_create(req: OcrRequest, run_now: int = 1):
    _source_file(req.source)  # validate early
    jid = jobsmod.enqueue(DB, 'ocr', {'source': req.source, 'lang': req.lang})
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    job = jobsmod.get(DB, jid)
    if job and job.get('status') == 'failed':
        raise HTTPException(500, job.get('error') or 'OCR failed')
    return {'job': job, 'result': (job or {}).get('result')}

@app.get('/api/ocr')
def ocr_list(source:str='', limit:int=20):
    limit = max(1, min(limit, 100))
    with connect() as c:
        if source:
            rows = c.execute('SELECT id, source_path, source_sha256, engine, lang, chars, substr(text,1,300) AS preview, created_at FROM ocr_results WHERE source_path=? ORDER BY created_at DESC LIMIT ?', (source, limit)).fetchall()
        else:
            rows = c.execute('SELECT id, source_path, source_sha256, engine, lang, chars, substr(text,1,300) AS preview, created_at FROM ocr_results ORDER BY created_at DESC LIMIT ?', (limit,)).fetchall()
    return {'results': [dict(r) for r in rows], 'count': len(rows)}

@app.get('/api/ocr/{oid}')
def ocr_get(oid:str):
    with connect() as c:
        row = c.execute('SELECT * FROM ocr_results WHERE id=?', (oid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Unknown OCR result')
    return dict(row)

# ---- Event readiness --------------------------------------------------------

READINESS_DIMENSIONS = [
  ('photographs', 'Gallery photographs'),
  ('documents', 'Articles / primary documents'),
  ('case_records', 'Case records'),
  ('claims', 'Claims tracked'),
  ('quotes', 'Quotes'),
  ('candidates', 'Review-queue leads'),
  ('assets', 'Uploaded assets'),
  ('videos', 'Videos'),
  ('contact_sheets', 'Contact sheets'),
  ('nexus', 'Nexus leads mapped'),
  ('spatial', 'Spatial leads'),
]

@app.get('/api/events/{event_id}/readiness')
def event_readiness(event_id:str):
    """How much material this archive holds for one event. Not a completeness claim."""
    meta = _gallery_meta(event_id)
    if not meta:
        raise HTTPException(404, 'Unknown event')
    data = _gallery_load()
    counts = {'photographs': len(data.get(event_id) or [])}
    with connect() as c:
        def one(sql, args=()):
            try:
                return c.execute(sql, args).fetchone()[0] or 0
            except sqlite3.Error:
                return 0
        counts['documents'] = one('SELECT COUNT(*) FROM articles WHERE event_id=?', (event_id,))
        counts['case_records'] = one('SELECT COUNT(*) FROM case_records WHERE event_id=?', (event_id,))
        counts['claims'] = one('SELECT COUNT(*) FROM claims WHERE event_id=?', (event_id,))
        counts['quotes'] = one('SELECT COUNT(*) FROM quotes WHERE event_id=?', (event_id,))
        counts['candidates'] = one('SELECT COUNT(*) FROM candidates WHERE event_id=?', (event_id,))
        counts['assets'] = one('SELECT COUNT(*) FROM assets WHERE event_id=?', (event_id,))
        counts['videos'] = one('SELECT COUNT(*) FROM videos WHERE event_id=?', (event_id,))
        counts['contact_sheets'] = one('SELECT COUNT(*) FROM contact_sheets WHERE event_id=?', (event_id,))
        counts['nexus'] = one('SELECT COUNT(*) FROM nexus_events WHERE wne_event_id=?', (event_id,))
        counts['spatial'] = one('SELECT COUNT(*) FROM spatial_leads WHERE event_id=?', (event_id,))
    dims, present = [], 0
    for key, label in READINESS_DIMENSIONS:
        n = counts.get(key, 0)
        ok = n > 0
        present += 1 if ok else 0
        dims.append({'key': key, 'label': label, 'count': n, 'present': ok})
    total = len(READINESS_DIMENSIONS)
    if present == 0:
        level = 'empty'
    elif present <= 2:
        level = 'seed'
    elif present <= 4:
        level = 'developing'
    elif present <= 6:
        level = 'substantial'
    else:
        level = 'deep'
    return {'event_id': event_id, 'name': meta['name'], 'year': meta['year'], 'category': meta['category'],
            'level': level, 'dimensions_present': present, 'dimensions_total': total,
            'dimensions': dims, 'gaps': [d['label'] for d in dims if not d['present']],
            'note': 'Readiness counts material in this archive only; it does not claim the historical record is complete.'}

# ---- Video / film intelligence ---------------------------------------------

def _video_view(con, vid):
    row = con.execute('SELECT * FROM videos WHERE id=?', (vid,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['probe'] = json.loads(d.pop('probe_json') or '{}')
    except ValueError:
        d['probe'] = {}
    frames = []
    for r in con.execute('SELECT id, timestamp_s, kind, path, width, height, scene_score FROM video_keyframes WHERE video_id=? ORDER BY timestamp_s, kind', (vid,)):
        f = dict(r)
        f['url'] = '/video/' + (f.get('path') or '')
        f['timestamp'] = procmod.fmt_timestamp(f.get('timestamp_s') or 0)
        frames.append(f)
    d['keyframes'] = frames
    segs = [dict(r) for r in con.execute('SELECT id, start_s, end_s, text, speaker, source FROM video_transcripts WHERE video_id=? ORDER BY start_s LIMIT 1000', (vid,))]
    for s in segs:
        s['timestamp'] = procmod.fmt_timestamp(s.get('start_s') or 0)
    d['transcript'] = segs
    return d

class VideoIngestRequest(BaseModel):
    path: str
    event_id: str = 'jfk'
    title: str = ''
    rights: Literal['unknown','public-domain','cc-by','cc-by-sa','permission','restricted'] = 'unknown'

@app.get('/api/video/catalog')
def video_catalog(event_id:str=''):
    with connect() as c:
        if event_id:
            rows = c.execute('SELECT * FROM videos WHERE event_id=? ORDER BY created_at DESC', (event_id,)).fetchall()
        else:
            rows = c.execute('SELECT * FROM videos ORDER BY created_at DESC').fetchall()
        items = []
        for r in rows:
            d = dict(r); d.pop('probe_json', None)
            d['keyframe_count'] = c.execute('SELECT COUNT(*) FROM video_keyframes WHERE video_id=?', (d['id'],)).fetchone()[0]
            d['transcript_segments'] = c.execute('SELECT COUNT(*) FROM video_transcripts WHERE video_id=?', (d['id'],)).fetchone()[0]
            items.append(d)
    return {'videos': items, 'count': len(items), 'ffmpeg': videomod.ffmpeg_available()}

@app.get('/api/video/sources')
def video_sources():
    roots = videomod.source_roots(ROOT, DATA)
    found, seen = [], set()
    for r in roots:
        try:
            base = Path(r)
            if not base.is_dir():
                continue
            for p in sorted(base.iterdir()):
                if not p.is_file() or p.suffix.lower() not in videomod.VIDEO_EXT:
                    continue
                key = str(p.resolve())
                if key in seen:
                    continue
                seen.add(key)
                found.append({'path': str(p), 'name': p.name, 'bytes': p.stat().st_size, 'root': str(base)})
        except OSError:
            continue
    with connect() as c:
        registered = {r['source_path'] for r in c.execute('SELECT source_path FROM videos').fetchall()}
    for f in found:
        f['registered'] = f['path'] in registered
    return {'sources': found, 'count': len(found), 'roots': [str(r) for r in roots if Path(r).is_dir()],
            'ffmpeg': videomod.ffmpeg_available()}

@app.post('/api/video/ingest')
def video_ingest(req: VideoIngestRequest, run_now: int = 1):
    if not _gallery_meta(req.event_id):
        raise HTTPException(400, 'Unknown event_id')
    roots = videomod.source_roots(ROOT, DATA)
    try:
        p = videomod.resolve_video_path(req.path, roots)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(400, str(exc))
    if not videomod.ffmpeg_available():
        raise HTTPException(503, 'ffmpeg/ffprobe are not installed in this runtime')
    jid = jobsmod.enqueue(DB, 'video_probe', {'path': str(p), 'event_id': req.event_id,
                                              'title': req.title, 'rights': req.rights})
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    job = jobsmod.get(DB, jid)
    if job and job.get('status') == 'failed':
        raise HTTPException(500, job.get('error') or 'Video probe failed')
    return {'job': job, 'result': (job or {}).get('result')}

@app.post('/api/video/{vid}/keyframes')
def video_keyframes(vid:str, run_now: int = 1, interval: float = 10.0, scene_threshold: float = 0.30, width: int = 640):
    with connect() as c:
        row = c.execute('SELECT id FROM videos WHERE id=?', (vid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Unknown video')
    if not videomod.ffmpeg_available():
        raise HTTPException(503, 'ffmpeg is not installed in this runtime')
    jid = jobsmod.enqueue(DB, 'video_keyframes', {'video_id': vid, 'interval': interval,
                                                   'scene_threshold': scene_threshold, 'width': width})
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    job = jobsmod.get(DB, jid)
    if job and job.get('status') == 'failed':
        raise HTTPException(500, job.get('error') or 'Keyframe extraction failed')
    return {'job': job, 'result': (job or {}).get('result')}

class TranscriptRequest(BaseModel):
    segments: list[dict] = []
    srt: str = ''
    vtt: str = ''
    text: str = ''
    source: str = 'import'

@app.post('/api/video/{vid}/transcript')
def video_transcript(vid:str, req: TranscriptRequest):
    with connect() as c:
        row = c.execute('SELECT id, duration_s FROM videos WHERE id=?', (vid,)).fetchone()
        if not row:
            raise HTTPException(404, 'Unknown video')
        segs = []
        if req.segments:
            for s in req.segments:
                if not isinstance(s, dict):
                    continue
                txt = str(s.get('text') or '').strip()
                if not txt:
                    continue
                try:
                    st = float(s.get('start_s') or 0)
                    en = float(s.get('end_s') if s.get('end_s') is not None else st)
                except (TypeError, ValueError):
                    st, en = 0.0, 0.0
                segs.append({'start_s': st, 'end_s': en, 'text': txt, 'speaker': str(s.get('speaker') or '')})
        elif req.srt or req.vtt:
            segs = procmod.parse_subtitles(req.srt or req.vtt)
        if not segs and (req.text or '').strip():
            segs = [{'start_s': 0.0, 'end_s': float(row['duration_s'] or 0),
                     'text': req.text.strip(), 'speaker': ''}]
        if not segs:
            raise HTTPException(400, 'No transcript text supplied')
        c.execute('DELETE FROM video_transcripts_fts WHERE rowid IN (SELECT rowid FROM video_transcripts WHERE video_id=?)', (vid,))
        c.execute('DELETE FROM video_transcripts WHERE video_id=?', (vid,))
        for s in segs:
            tid = uuid.uuid4().hex[:16]
            cur = c.execute('INSERT INTO video_transcripts(id,video_id,start_s,end_s,text,speaker,source,created_at) VALUES(?,?,?,?,?,?,?,?)',
                            (tid, vid, s['start_s'], s['end_s'], s['text'], s['speaker'], req.source or 'import', now()))
            c.execute('INSERT OR REPLACE INTO video_transcripts_fts(rowid, text, speaker) VALUES(?,?,?)',
                      (cur.lastrowid, s['text'], s['speaker']))
    return {'video_id': vid, 'segments': len(segs), 'source': req.source or 'import'}

@app.get('/api/video/search')
def video_search(q:str='', limit:int=25):
    q = (q or '').strip()
    if len(q) < 2:
        return {'query': q, 'results': [], 'hint': 'Type at least 2 characters.'}
    limit = max(1, min(limit, 100))
    with connect() as c:
        try:
            phrase = '"%s"' % q.replace('"', '""')
            rows = c.execute("""SELECT vt.video_id, vt.start_s, vt.end_s, vt.text, vt.speaker,
                                       v.title, v.event_id
                                FROM video_transcripts_fts f
                                JOIN video_transcripts vt ON vt.rowid = f.rowid
                                JOIN videos v ON v.id = vt.video_id
                                WHERE video_transcripts_fts MATCH ? ORDER BY rank LIMIT ?""",
                             (phrase, limit)).fetchall()
        except sqlite3.Error:
            like = '%' + q + '%'
            rows = c.execute("""SELECT vt.video_id, vt.start_s, vt.end_s, vt.text, vt.speaker,
                                       v.title, v.event_id
                                FROM video_transcripts vt JOIN videos v ON v.id = vt.video_id
                                WHERE vt.text LIKE ? LIMIT ?""", (like, limit)).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d['timestamp'] = procmod.fmt_timestamp(d.get('start_s') or 0)
        results.append(d)
    return {'query': q, 'results': results, 'count': len(results)}

@app.get('/api/video/{vid}')
def video_detail(vid:str):
    with connect() as c:
        d = _video_view(c, vid)
    if not d:
        raise HTTPException(404, 'Unknown video')
    return d


# ---- Cross-application peers (Phase 8) --------------------------------------
# Read-only health probe of the other WNE services on this machine. The peer
# list lives in peers.json so it can be updated without touching code.

PEERS_FILE = ROOT / 'peers.json'

def _peers_config():
    try:
        data = json.loads(PEERS_FILE.read_text(encoding='utf-8'))
        return data.get('peers') or []
    except (OSError, ValueError):
        return []

def _probe_json(url, timeout=3.5):
    started = time.time()
    try:
        req = Request(url, headers={'User-Agent': 'wne-visual-archive/2.9 (health probe)'})
        with urlopen(req, timeout=timeout) as r:
            raw = r.read(200000)
            try:
                body = json.loads(raw.decode('utf-8', 'replace'))
            except ValueError:
                body = {'raw': raw[:200].decode('utf-8', 'replace')}
            return {'ok': True, 'status': r.status, 'latency_ms': round((time.time() - started) * 1000, 1), 'body': body}
    except HTTPError as e:
        return {'ok': False, 'status': e.code, 'latency_ms': round((time.time() - started) * 1000, 1), 'error': 'HTTP %s' % e.code}
    except Exception as e:  # noqa: BLE001 - URLError, timeout, socket errors
        return {'ok': False, 'status': None, 'latency_ms': round((time.time() - started) * 1000, 1), 'error': str(e)[:160]}

@app.get('/api/integration/peers')
def integration_peers():
    """Probe the configured WNE peer services (read-only)."""
    out = []
    for p in _peers_config():
        base = (p.get('base_url') or '').rstrip('/')
        entry = {'id': p.get('id'), 'name': p.get('name'), 'base_url': base}
        if not base:
            entry.update(reachable=False, error='no base_url')
            out.append(entry)
            continue
        h = _probe_json(base + (p.get('health') or '/health'))
        if not h.get('ok') and ('127.0.0.1' in base or 'localhost' in base):
            # Inside Docker the host loopback is reachable as host.docker.internal
            alt = base.replace('127.0.0.1', 'host.docker.internal').replace('localhost', 'host.docker.internal')
            h2 = _probe_json(alt + (p.get('health') or '/health'))
            if h2.get('ok'):
                h = h2
                base = alt
                entry['via'] = 'host.docker.internal'
        entry['reachable'] = bool(h.get('ok'))
        entry['latency_ms'] = h.get('latency_ms')
        if h.get('ok'):
            body = h.get('body') or {}
            entry['status'] = body.get('status') or body.get('ok')
            entry['app_id'] = body.get('app_id') or body.get('id') or ''
            entry['version'] = body.get('version') or ''
            entry['health'] = body
        else:
            entry['error'] = h.get('error') or ('HTTP %s' % h.get('status'))
        caps = p.get('capabilities')
        if caps and entry['reachable']:
            c = _probe_json(base + caps)
            if c.get('ok'):
                entry['capabilities'] = c.get('body')
        out.append(entry)
    return {'schema': 'wne.peer-health.v1', 'probed_at': now(), 'peers': out,
            'reachable': sum(1 for x in out if x.get('reachable')), 'total': len(out),
            'note': 'Read-only health probes. Unreachable peers are reported, not hidden.'}

@app.get('/api/integration/peers/config')
def integration_peers_config():
    return {'schema': 'wne.peers.v1', 'peers': _peers_config(),
            'note': 'Edit peers.json in the application root to add or change a peer.'}


# ---- Wikimedia Commons categories + gallery harvest (Phase 4 expansion) -----
# Curated per-event categories (commons_categories.json) use the categorymembers
# generator, which is not hit by the anonymous Commons search rate limit.
# Harvest downloads category thumbnails (<=1280px) through the same QC and
# near-duplicate gate as the crawler; originals are not downloaded.

@app.get('/api/commons/categories')
def commons_categories(event_id:str=''):
    return {'schema':'wne.commons-categories.v1','event_id':event_id,
            'categories':connmod.commons_categories_for(event_id),
            'note':'Curated Wikimedia Commons categories per event, verified against the Commons API. Use /api/commons/category?title= to list files.'}

@app.get('/api/commons/category')
def commons_category_files(title:str, limit:int=24):
    if not title.startswith('Category:'):
        raise HTTPException(400, 'title must start with Category:')
    limit = max(1, min(limit, 50))
    try:
        entries, more = connmod.commons_category(title, limit)
    except Exception as exc:
        raise HTTPException(502, 'Commons category request failed: ' + type(exc).__name__)
    return {'category': title, 'results': entries, 'count': len(entries), 'has_more': more,
            'original_downloads': 0}

class CommonsHarvestRequest(BaseModel):
    event_id: str
    category: str
    limit: int = 12

def _job_commons_harvest(payload, progress):
    event_id = str(payload.get('event_id') or '')
    category = str(payload.get('category') or '')
    if not _gallery_meta(event_id):
        raise ValueError('Unknown event: %s' % event_id)
    if not category.startswith('Category:'):
        raise ValueError('category must start with Category:')
    limit = max(1, min(int(payload.get('limit') or 12), 30))
    entries, _more = connmod.commons_category(category, limit)
    if not entries:
        raise ValueError('No files returned for ' + category)
    pipeline = mediapipe.DerivativePipeline(DB, MEDIA_CACHE)
    accepted = skipped = failed = curation_rejected = 0
    added = []
    total = len(entries)
    for i, e in enumerate(entries):
        progress(0.05 + 0.9 * (i / max(1, total)))
        src = e.get('source_url'); prev = e.get('preview_url')
        if not src or not prev:
            skipped += 1; continue
        rid = hashlib.sha1(src.encode()).hexdigest()[:16]
        try:
            res = pipeline.process(rid, prev, collection=event_id, provider='commons',
                                   title=(e.get('title') or '')[:180], source_url=src,
                                   rights=e.get('license') or 'unknown', license=e.get('license') or '',
                                   media_type='image', width=mediapipe.HERO_WIDTH)
        except Exception:
            failed += 1; continue
        if res.get('status') != 'ready' or res.get('qc_state') not in ('pass', 'warn'):
            failed += 1; continue
        dup = pipeline.find_near_duplicates(res.get('phash'), res.get('dhash'))
        if isinstance(dup, list):
            dup = [d for d in dup if d.get('id') != res.get('id')]
        elif dup and dup == res.get('id'):
            dup = []
        if dup:
            skipped += 1; continue
        # gallery curation: page-scan / size / frame / soft / modern checks
        cur = {'state': 'pick', 'score': 0, 'reasons': []}
        try:
            cur_file = MEDIA_CACHE / str(res.get('id')) / '640.webp'
            if not cur_file.is_file():
                cur_file = MEDIA_CACHE / str(res.get('id')) / '1280.webp'
            with Image.open(cur_file) as im:
                im = im.convert('RGB')
                white, ink = mediapipe.white_ink_fraction(im)
            with connect() as cc:
                rr = cc.execute('SELECT year FROM events WHERE id=?', (event_id,)).fetchone()
            cur = mediapipe.curate_candidate(e.get('title') or '', res.get('width') or 0, res.get('height') or 0,
                                             res.get('sharpness') or 0, white, ink, rr['year'] if rr else None)
        except Exception:
            pass
        with connect() as cc:
            cc.execute("UPDATE media_derivatives SET gallery_state=?, gallery_score=?, gallery_reasons=? WHERE id=?",
                       (cur['state'], cur.get('score') or 0, json.dumps(cur.get('reasons') or []), res.get('id')))
        if cur['state'] != 'pick':
            curation_rejected += 1; continue
        accepted += 1
        added.append({'id': res.get('id'), 'title': (e.get('title') or '')[:160],
                      'license': e.get('license') or '', 'source_url': src})
    return {'event_id': event_id, 'category': category, 'accepted': accepted, 'skipped': skipped,
            'failed': failed, 'curation_rejected': curation_rejected, 'considered': total, 'items': added}

@app.post('/api/commons/harvest')
def commons_harvest(req: CommonsHarvestRequest, run_now: int = 1):
    if not _gallery_meta(req.event_id):
        raise HTTPException(404, 'Unknown event')
    if not req.category.startswith('Category:'):
        raise HTTPException(400, 'category must start with Category:')
    jid = jobsmod.enqueue(DB, 'commons_harvest', {'event_id': req.event_id, 'category': req.category,
                                                    'limit': max(1, min(req.limit, 30))})
    if run_now:
        claimed = jobsmod.claim_specific(DB, jid)
        if claimed:
            jobsmod.run_job(DB, claimed, JOB_HANDLERS)
    job = jobsmod.get(DB, jid)
    if job and job.get('status') == 'failed':
        raise HTTPException(500, job.get('error') or 'Commons harvest failed')
    return {'job': job, 'result': (job or {}).get('result')}

JOB_HANDLERS['commons_harvest'] = _job_commons_harvest

# gallery curation columns (2026-12-31)
with connect() as _gc:
    _gcols = {r[1] for r in _gc.execute('PRAGMA table_info(media_derivatives)')}
    for _c, _ddl in (('gallery_state', "TEXT NOT NULL DEFAULT ''"), ('gallery_score', 'REAL NOT NULL DEFAULT 0'),
                     ('gallery_reasons', "TEXT NOT NULL DEFAULT ''")):
        if _c not in _gcols:
            _gc.execute('ALTER TABLE media_derivatives ADD COLUMN %s %s' % (_c, _ddl))
    _gc.commit()


# ============================================================================
# WNE Cite — evidence-grade citations, Evidence Packs, KPI scoreboard
# ============================================================================
import cite as citemod
import html as _html

citemod.ensure_schema(DB)
CITE_BASE = 'http://127.0.0.1:18904'
_CITE_SHA = {}


def _cite_sha(path):
    try:
        st = os.stat(path)
    except OSError:
        return ''
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _CITE_SHA:
        try:
            _CITE_SHA[key] = citemod.sha256_file(path)
        except OSError:
            return ''
    return _CITE_SHA[key]


def _cite_event(event_id):
    ev = next((e for e in EVENTS if e[0] == event_id), None)
    return (ev[1], ev[2]) if ev else (event_id or '', '')


def _cite_build(cid):
    kind, raw = citemod.parse_cite_id(cid)
    if not kind:
        return None
    base = {'schema': 'wne.citation.v1', 'id': cid, 'kind': citemod.KIND_NAMES.get(kind, kind),
            'kind_code': kind, 'permalink': CITE_BASE + '/cite/' + cid, 'retrieved': citemod.now()[:10]}
    with connect() as con:
        if kind in ('p', 'lp'):
            if kind == 'p':
                r = con.execute('SELECT * FROM media_derivatives WHERE id=?', (raw,)).fetchone()
                if not r:
                    return None
                ev_id = (r['collection'] or '').split('/')[0]
                ev_name, ev_year = _cite_event(ev_id)
                frow = con.execute('SELECT width, format, path FROM media_derivative_files WHERE derivative_id=? ORDER BY width DESC LIMIT 1', (raw,)).fetchone()
                sha = ''
                img_url = ''
                if frow:
                    pth = frow['path'] or ''
                    cand = Path(pth) if pth.startswith('/') else (DATA / pth)
                    if cand.is_file():
                        sha = _cite_sha(cand)
                    if frow['width'] is not None:
                        img_url = CITE_BASE + '/deriv/%s/%d.%s' % (raw, frow['width'], frow['format'])
                base.update({'title': r['title'] or 'Untitled', 'event_id': ev_id, 'event_name': ev_name, 'event_year': ev_year,
                             'source_name': r['provider'] or '', 'source_url': r['source_url'] or '',
                             'rights': r['rights'] or 'unknown', 'license': r['license'] or '',
                             'creator': '', 'date': '', 'sha256': sha, 'width': r['width'], 'height': r['height'],
                             'image_url': img_url, 'locator': {'type': 'image', 'width': r['width'], 'height': r['height']}})
            else:
                data = _gallery_load()
                found = None
                for ev_key, items in data.items():
                    if ev_key.startswith('__') or not isinstance(items, list):
                        continue
                    for it in items:
                        if hashlib.sha1((it.get('thumb') or '').encode()).hexdigest()[:12] == raw:
                            found = (ev_key, it)
                            break
                    if found:
                        break
                if not found:
                    return None
                ev_id, it = found
                ev_name, ev_year = _cite_event(ev_id)
                full_rel = (it.get('full') or '').lstrip('/')
                sha = _cite_sha(ROOT / full_rel) if full_rel else ''
                base.update({'title': it.get('caption') or 'Untitled', 'event_id': ev_id, 'event_name': ev_name, 'event_year': ev_year,
                             'source_name': it.get('source_name') or 'WNE local archive', 'source_url': it.get('source_url') or '',
                             'rights': it.get('rights') or 'unknown', 'license': it.get('license') or '',
                             'creator': it.get('creator') or '', 'date': it.get('date') or '', 'sha256': sha,
                             'width': it.get('width'), 'height': it.get('height'),
                             'image_url': (CITE_BASE + '/' + full_rel) if full_rel else '',
                             'locator': {'type': 'image', 'width': it.get('width'), 'height': it.get('height')},
                             'notes': it.get('why') or ''})
        elif kind == 'v':
            r = con.execute('SELECT * FROM videos WHERE id=?', (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            base.update({'title': r['title'] or 'Untitled', 'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': 'local video source', 'source_url': '', 'rights': r['rights'] or 'unknown', 'license': '',
                         'creator': '', 'date': '', 'sha256': r['source_sha256'] or '', 'duration_s': r['duration_s'],
                         'locator': {'type': 'video', 'duration_s': r['duration_s']}})
        elif kind == 'k':
            r = con.execute("""SELECT k.*, v.title AS vtitle, v.event_id AS event_id FROM video_keyframes k
                               JOIN videos v ON v.id = k.video_id WHERE k.id=?""", (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            ts = r['timestamp_s'] or 0
            base.update({'title': '%s @ %s' % (r['vtitle'] or 'Video', procmod.fmt_timestamp(ts)),
                         'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': 'video keyframe', 'source_url': '', 'rights': 'unknown', 'license': '',
                         'creator': '', 'date': '', 'sha256': r['sha256'] or '',
                         'image_url': CITE_BASE + '/video/' + (r['path'] or ''),
                         'locator': {'type': 'video_keyframe', 'timecode': procmod.fmt_timestamp(ts), 'seconds': ts,
                                     'kind': r['kind'] or 'interval'}})
        elif kind == 'q':
            r = con.execute('SELECT * FROM quotes WHERE id=?', (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            art = con.execute('SELECT source_url, title, author, publication FROM articles WHERE id=?', (r['article_id'],)).fetchone() if r['article_id'] else None
            base.update({'title': (r['text'] or '')[:160] or 'Quote', 'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': (art['publication'] if art else '') or 'WNE text corpus',
                         'source_url': (art['source_url'] if art else '') or '',
                         'creator': r['speaker'] or '', 'date': '', 'rights': 'unknown', 'license': '', 'sha256': '',
                         'locator': {'type': 'quote', 'locator': r['locator'] or '', 'page': r['page_ref'] or '', 'timecode': r['timecode'] or ''},
                         'quote': r['text'] or '', 'speaker': r['speaker'] or ''})
        elif kind == 'a':
            r = con.execute('SELECT * FROM articles WHERE id=?', (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            base.update({'title': r['title'] or 'Untitled', 'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': r['publication'] or '', 'source_url': r['source_url'] or '',
                         'rights': r['rights_status'] or 'unknown', 'license': '', 'authenticity_lane': r['authenticity_lane'] or 'unverified',
                         'creator': r['author'] or '', 'date': (r['published_at'] or '')[:10], 'sha256': r['text_hash'] or '',
                         'locator': {'type': 'article', 'published_at': r['published_at'] or ''}})
        elif kind == 'c':
            r = con.execute('SELECT * FROM claims WHERE id=?', (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            base.update({'title': r['statement'] or '', 'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': 'WNE claim register', 'source_url': '', 'rights': 'unknown', 'license': '',
                         'creator': '', 'date': str(r['first_use_year']) if r['first_use_year'] else '', 'sha256': '',
                         'locator': {'type': 'claim', 'status': r['status'] or '', 'origin_ref': r['origin_ref'] or ''}})
        elif kind == 'cr':
            r = con.execute('SELECT * FROM case_records WHERE id=?', (raw,)).fetchone()
            if not r:
                return None
            ev_name, ev_year = _cite_event(r['event_id'] or '')
            base.update({'title': r['name'] or '', 'event_id': r['event_id'] or '', 'event_name': ev_name, 'event_year': ev_year,
                         'source_name': r['source'] or 'WNE case records', 'source_url': r['source_url'] or '',
                         'rights': 'unknown', 'license': '', 'creator': '', 'date': r['years'] or '', 'sha256': '',
                         'locator': {'type': 'case_record', 'status': r['status'] or '', 'years': r['years'] or ''}})
        elif kind == 'nx':
            r = con.execute('SELECT * FROM nexus_events WHERE id=?', (int(raw) if str(raw).isdigit() else raw,)).fetchone()
            if not r:
                return None
            ev_id = r['wne_event_id'] or ''
            ev_name, ev_year = _cite_event(ev_id)
            base.update({'title': r['name'] or '', 'event_id': ev_id, 'event_name': ev_name, 'event_year': ev_year or r['year'] or '',
                         'source_name': r['source'] or 'WNE Nexus', 'source_url': '', 'rights': 'unknown', 'license': '',
                         'creator': '', 'date': r['year'] or '', 'sha256': '',
                         'locator': {'type': 'nexus_event', 'region': r['region'] or '', 'year': r['year'],
                                     'status': r['status'] or '', 'evidence_tier': r['evidence_tier'] or ''}})
        else:
            return None
    base['formats'] = citemod.formats(base)
    with connect() as c2:
        ck = c2.execute('SELECT * FROM cite_checks WHERE cite_id=?', (cid,)).fetchone()
    if ck:
        base['verified'] = {'status': ck['status'], 'checked_at': ck['checked_at'], 'http_status': ck['http_status'],
                            'detail': ck['detail'] or ''}
    else:
        base['verified'] = {'status': 'unchecked'}
    return base


def _cite_is_http(url):
    return isinstance(url, str) and url.startswith(('http://', 'https://'))


@app.get('/api/cite/{cite_id}')
def cite_get(cite_id: str, style: str = ''):
    c = _cite_build(cite_id)
    if not c:
        raise HTTPException(404, 'Unknown citation id')
    if style:
        return PlainTextResponse(c['formats'].get(style) or c['formats']['chicago'])
    return c


@app.get('/api/cite/{cite_id}/formats')
def cite_formats(cite_id: str):
    c = _cite_build(cite_id)
    if not c:
        raise HTTPException(404, 'Unknown citation id')
    return {'id': cite_id, 'kind': c['kind'], 'formats': c['formats'], 'verified': c['verified']}


@app.post('/api/cite/{cite_id}/check')
def cite_check(cite_id: str):
    c = _cite_build(cite_id)
    if not c:
        raise HTTPException(404, 'Unknown citation id')
    url = c.get('source_url') or ''
    status = 'no-url'
    http_status = None
    detail = ''
    if _cite_is_http(url):
        try:
            req = Request(url, headers={'User-Agent': 'WNE-VisualArchive/2.9 (cite-check; https://github.com/seeblack901-sketch/WNE-VisualArchive)'})
            with urlopen(req, timeout=12) as r:
                http_status = r.status
                status = 'verified' if 200 <= r.status < 400 else 'dead'
                detail = 'content-type: ' + (r.headers.get('Content-Type', '') or '')[:60]
        except HTTPError as exc:
            http_status = exc.code
            status = 'dead' if exc.code in (404, 410) else 'error'
            detail = 'HTTP %d' % exc.code
        except Exception as exc:  # noqa: BLE001
            status = 'error'
            detail = type(exc).__name__
    elif c.get('sha256'):
        status = 'verified'
        detail = 'local object; sha256 ' + c['sha256'][:16]
    checked_at = citemod.now()
    with connect() as cc:
        cc.execute("""INSERT INTO cite_checks(cite_id,url,checked_at,status,http_status,detail,snapshot_url)
                      VALUES(?,?,?,?,?,?,?)
                      ON CONFLICT(cite_id) DO UPDATE SET url=excluded.url, checked_at=excluded.checked_at,
                      status=excluded.status, http_status=excluded.http_status, detail=excluded.detail,
                      snapshot_url=excluded.snapshot_url""",
                   (cite_id, url, checked_at, status, http_status, detail, ''))
    return {'cite_id': cite_id, 'status': status, 'http_status': http_status, 'detail': detail, 'checked_at': checked_at}


@app.get('/cite/{cite_id}')
def cite_page(cite_id: str):
    c = _cite_build(cite_id)
    if not c:
        raise HTTPException(404, 'Unknown citation')
    f = c['formats']
    esc = _html.escape
    img = ('<img src="%s" alt="%s" style="max-width:100%%;max-height:60vh;border-radius:10px;background:#0e1116">'
           % (esc(c['image_url']), esc((c.get('title') or '')[:80]))) if c.get('image_url') else ''
    quote = ('<blockquote style="font-size:1.05rem;border-left:3px solid #c9a860;padding-left:14px;margin:0 0 8px">%s</blockquote><p style="color:#7a7466;margin-top:0">— %s</p>'
             % (esc(c.get('quote', '')), esc(c.get('speaker', '')))) if c.get('quote') else ''
    pairs = [('Kind', c.get('kind')), ('Event', c.get('event_name') or ''), ('Source', c.get('source_name') or ''),
             ('Source URL', c.get('source_url') or '—'), ('Rights', c.get('rights') or ''), ('Licence', c.get('license') or '—'),
             ('SHA-256', c.get('sha256') or '—'), ('Verified', (c.get('verified') or {}).get('status', 'unchecked')),
             ('Locator', json.dumps(c.get('locator') or {}, ensure_ascii=False))]
    rows = ''.join('<tr><td>%s</td><td>%s</td></tr>' % (esc(k), esc(str(v))) for k, v in pairs)
    fm = ''.join('<div style="margin:8px 0"><span style="display:block;font:600 10px system-ui;letter-spacing:.1em;text-transform:uppercase;color:#8a7a55">%s</span><code style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;background:#f2ede0;padding:4px 6px;border-radius:4px;display:inline-block;word-break:break-all">%s</code></div>'
                 % (esc(name), esc(f[key])) for name, key in (('Chicago', 'chicago'), ('MLA', 'mla'), ('APA', 'apa'),
                                                              ('WNE script', 'wne'), ('Credit line', 'credit'), ('Permalink', 'permalink')))
    page = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s — WNE Cite</title><style>body{font-family:Georgia,'Times New Roman',serif;background:#f5f1e8;color:#1c1e22;margin:0;padding:32px;line-height:1.45}
main{max-width:860px;margin:0 auto} .k{font:600 11px/1.4 system-ui;letter-spacing:.12em;text-transform:uppercase;color:#8a7a55}
h1{font-size:30px;margin:.3em 0 .2em} .card{background:#fffdf7;border:1px solid #d8d2c2;border-radius:12px;padding:18px 20px;margin:16px 0}
table{border-collapse:collapse;width:100%%} td{border-bottom:1px solid #ece6d6;padding:6px 4px;font-size:14px;vertical-align:top;word-break:break-all}
td:first-child{color:#7a7466;width:120px} a{color:#8a5a12}</style></head><body><main>
<div class="k">WNE Cite · evidence-grade citation</div><h1>%s</h1>
<p><a href="/">← Visual Archive</a> · <a href="%s">API JSON</a></p>
%s%s<div class="card"><table>%s</table></div>
<div class="card"><div class="k" style="margin-bottom:6px">Cite this</div>%s</div>
<p class="k">WNE Visual Archive · %s</p></main></body></html>""" % (
        esc(c['title'][:60]), esc(c['title']), esc('/api/cite/' + cite_id), img, quote, rows, fm, esc(c['id']))
    return HTMLResponse(page)


# ---- Evidence Pack -----------------------------------------------------------

def _photo_cite_id(p):
    if p.get('id'):
        return citemod.make_id('p', p['id'])
    return citemod.make_id('lp', hashlib.sha1((p.get('thumb') or '').encode()).hexdigest()[:12])


@app.get('/api/evidence-pack/{event_id}')
def evidence_pack(event_id: str, format: str = 'md'):
    meta = _gallery_meta(event_id)
    if not meta:
        raise HTTPException(404, 'Unknown event')
    data = _gallery_load()
    photos = data.get(event_id) or []
    with connect() as c:
        claims_l = [dict(r) for r in c.execute('SELECT id, statement, status, origin_ref, first_use_year, last_use_year FROM claims WHERE event_id=? ORDER BY rowid', (event_id,))]
        quotes_l = [dict(r) for r in c.execute('SELECT id, speaker, text, locator, page_ref, timecode FROM quotes WHERE event_id=? ORDER BY rowid LIMIT 60', (event_id,))]
        articles_l = [dict(r) for r in c.execute('SELECT id, title, publication, published_at, source_url, rights_status FROM articles WHERE event_id=? ORDER BY rowid LIMIT 40', (event_id,))]
        cases_l = [dict(r) for r in c.execute('SELECT id, name, years, status, source, source_url FROM case_records WHERE event_id=? ORDER BY y0, name', (event_id,))]
        vids_l = [dict(r) for r in c.execute('SELECT id, title, duration_s FROM videos WHERE event_id=? ORDER BY created_at', (event_id,))]
    rights = {}
    for p in photos:
        r0 = (p.get('rights') or 'unknown').strip() or 'unknown'
        rights[r0] = rights.get(r0, 0) + 1
    pack = {'schema': 'wne.evidence-pack.v1', 'event': {'id': event_id, **meta}, 'generated': citemod.now()[:10],
            'claims': claims_l, 'quotes': quotes_l, 'articles': articles_l, 'case_records': cases_l, 'videos': vids_l,
            'photos': [{'cite_id': _photo_cite_id(p), 'caption': p.get('caption'), 'width': p.get('width'), 'height': p.get('height'),
                        'rights': p.get('rights') or 'unknown', 'license': p.get('license') or '',
                        'source_url': p.get('source_url') or '', 'source_name': p.get('source_name') or '',
                        'origin': p.get('origin') or ''} for p in photos],
            'rights_summary': rights}
    if format == 'json':
        return pack
    L = ['# Evidence Pack — %s (%s)' % (meta['name'], meta.get('year') or ''), '',
         '_WNE Visual Archive · evidence-pack v1 · generated %s_' % pack['generated'], '']
    L.append('## Claims (%d)' % len(claims_l))
    for c_ in claims_l:
        L.append('- **%s** — %s%s  ' % (c_['status'], (c_['statement'] or '')[:320], (' · ' + c_['origin_ref']) if c_.get('origin_ref') else ''))
        L.append('  `cite %s`' % citemod.make_id('c', c_['id']))
    L.append('')
    L.append('## Quotes (%d)' % len(quotes_l))
    for q in quotes_l:
        loc = q.get('locator') or q.get('page_ref') or q.get('timecode') or ''
        L.append('- "%s" — %s%s · `cite %s`' % ((q['text'] or '')[:240], q.get('speaker') or 'unknown',
                                                  (' (' + loc + ')') if loc else '', citemod.make_id('q', q['id'])))
    L.append('')
    L.append('## Photos (%d)' % len(photos))
    for i, p in enumerate(photos, 1):
        lic = p.get('license') or ''
        rts = p.get('rights') or 'unknown'
        L.append('%d. **%s** — %s×%s — rights: %s%s — %s — `cite %s`' % (
            i, p.get('caption') or 'Untitled', p.get('width'), p.get('height'), rts,
            (' (' + lic + ')') if lic and lic != rts else '', (p.get('source_url') or 'local archive'), _photo_cite_id(p)))
    L.append('')
    L.append('## Articles & documents (%d)' % len(articles_l))
    for a in articles_l:
        L.append('- %s%s%s — `cite %s`' % (a['title'] or 'Untitled', (' · ' + a['publication']) if a.get('publication') else '',
                                           (' — ' + a['source_url']) if a.get('source_url') else '', citemod.make_id('a', a['id'])))
    L.append('')
    L.append('## Case records (%d)' % len(cases_l))
    for cse in cases_l:
        L.append('- **%s** (%s) — %s — %s — `cite %s`' % (cse['name'], cse.get('status') or 'unassessed', cse.get('years') or '',
                                                         (cse.get('source') or '')[:80], citemod.make_id('cr', cse['id'])))
    L.append('')
    L.append('## Video (%d)' % len(vids_l))
    for v in vids_l:
        L.append('- %s (%.1fs) — `cite %s`' % (v['title'] or 'Untitled', v.get('duration_s') or 0, citemod.make_id('v', v['id'])))
    L.append('')
    L.append('## Rights summary')
    for k, v in sorted(rights.items(), key=lambda x: -x[1]):
        L.append('- %s: %d' % (k, v))
    L.append('')
    L.append('_Each cite id resolves at /cite/<id> and /api/cite/<id> (JSON, formats, cite-check)._')
    return PlainTextResponse('\n'.join(L), media_type='text/markdown; charset=utf-8')


# ---- KPI scoreboard ----------------------------------------------------------

@app.get('/api/kpis')
def kpis():
    data = _gallery_load()
    all_ev = {e[0] for e in EVENTS}
    photo_events = {k: len(v) for k, v in data.items() if k in all_ev and isinstance(v, list) and v}
    with connect() as c:
        def one(sql, args=()):
            try:
                return c.execute(sql, args).fetchone()[0] or 0
            except sqlite3.Error:
                return 0
        def ids(sql, args=()):
            try:
                return {r[0] for r in c.execute(sql, args).fetchall() if r[0]}
            except sqlite3.Error:
                return set()
        arts = ids('SELECT DISTINCT event_id FROM articles')
        claims_ev = ids('SELECT DISTINCT event_id FROM claims')
        quotes_ev = ids('SELECT DISTINCT event_id FROM quotes')
        cases_ev = ids('SELECT DISTINCT event_id FROM case_records')
        vids_ev = ids('SELECT DISTINCT event_id FROM videos')
        sp_ev = ids('SELECT DISTINCT event_id FROM spatial_leads')
        nx_ev = ids("SELECT DISTINCT wne_event_id FROM nexus_events WHERE wne_event_id IS NOT NULL AND wne_event_id != ''")
        cand_ev = ids('SELECT DISTINCT event_id FROM candidates')
        asset_ev = ids('SELECT DISTINCT event_id FROM assets')
        cs_ev = ids('SELECT DISTINCT event_id FROM contact_sheets')
        jobs = {r['status']: r['n'] for r in c.execute('SELECT status, COUNT(*) n FROM jobs GROUP BY status')}
        checks = {r['status']: r['n'] for r in c.execute('SELECT status, COUNT(*) n FROM cite_checks GROUP BY status')}
    counts = {'empty': 0, 'seed': 0, 'developing': 0, 'substantial': 0, 'deep': 0}
    for ev in all_ev:
        # same 11 dimensions and thresholds as /api/events/{id}/readiness
        present = sum([ev in photo_events, ev in arts, ev in cases_ev, ev in claims_ev, ev in quotes_ev,
                       ev in cand_ev, ev in asset_ev, ev in vids_ev, ev in cs_ev, ev in nx_ev, ev in sp_ev])
        if present == 0:
            counts['empty'] += 1
        elif present <= 2:
            counts['seed'] += 1
        elif present <= 4:
            counts['developing'] += 1
        elif present <= 6:
            counts['substantial'] += 1
        else:
            counts['deep'] += 1
    return {'schema': 'wne.visual-archive.kpis.v1', 'generated': citemod.now(),
            'events': {'total': len(all_ev), **counts},
            'depth_rule': 'same 11 dimensions as /api/events/{id}/readiness: 0 empty, <=2 seed, <=4 developing, <=6 substantial, 7+ deep',
            'galleries': {'events': len(photo_events), 'photos': sum(photo_events.values())},
            'with_documents': len(arts), 'with_case_records': len(cases_ev), 'with_videos': len(vids_ev),
            'with_nexus_leads': len(nx_ev), 'with_spatial': len(sp_ev),
            'text': {'articles': one('SELECT COUNT(*) FROM articles'), 'quotes': one('SELECT COUNT(*) FROM quotes'),
                     'claims': one('SELECT COUNT(*) FROM claims')},
            'videos': one('SELECT COUNT(*) FROM videos'), 'keyframes': one('SELECT COUNT(*) FROM video_keyframes'),
            'transcript_segments': one('SELECT COUNT(*) FROM video_transcripts'),
            'cases': one('SELECT COUNT(*) FROM case_records'), 'nexus_events': one('SELECT COUNT(*) FROM nexus_events'),
            'image_desk': one('SELECT COUNT(*) FROM image_desk'),
            'jobs': jobs, 'cite_checks': checks,
            'sources_active': len([p for p in discovery_providers() if p.get('active')])}
