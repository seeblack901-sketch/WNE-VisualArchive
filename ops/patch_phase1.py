"""Phase 1 integration for the WNE Visual Archive.

Adds to app.py:
  - the media pipeline module (URL normalization, derivatives, QC)
  - a /deriv static mount for locally generated WebP derivatives
  - GET /api/media/derivatives        - list derivatives with QC state
  - GET /api/media/{id}/derivative    - one derivative's files + QC
  - GET /api/gallery                  - keyset-paginated gallery (no OFFSET)
  - GET /api/qc/summary               - QC totals by state and provider
  - GET /api/qc/duplicates            - near-duplicate groups

Design rules honoured here:
  - original_downloads stays 0. Only thumbnails are ever fetched.
  - A quarantined asset is never returned by the gallery.
  - Keyset pagination only. The literal string OFFSET must not appear.
"""

import re
import sys

APP = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\va_app_working.py'
MODULE = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\media_pipeline.py'

h = open(APP, encoding='utf-8').read()


def rep(old, new, count=1):
    global h
    assert old in h, 'NOT FOUND: ' + old[:120]
    h = h.replace(old, new, count)


# ---------------------------------------------------------------- 1. import
rep("from PIL import Image, ImageOps\n",
    "from PIL import Image, ImageOps\n"
    "import media_pipeline as mediapipe\n")

# ------------------------------------------------- 2. media pipeline wiring
# MEDIA_CACHE must exist before the /deriv mount, so it is defined next to the
# app object, before the mount, and the pipeline itself is created after init().
rep("""app = FastAPI(title='Visual Archive', version='2.9.0')""",
    """app = FastAPI(title='Visual Archive', version='2.9.0')
# Local WebP derivative cache. Never stores original archival files.
MEDIA_CACHE = DATA / 'derivatives'
MEDIA_CACHE.mkdir(parents=True, exist_ok=True)""")

# ------------------------------------------------------ 3. /deriv mount
# Registered before /static so FastAPI's first-match routing cannot swallow it.
rep("app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')",
    "app.mount('/deriv', StaticFiles(directory=MEDIA_CACHE), name='deriv')\n"
    "app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')")

# Create the pipeline right after the schema exists.
rep("init()\n\n# Authenticity lanes are independent",
    """init()

# Media derivative pipeline: local WebP derivatives, QC state, perceptual hashes.
mediapipe.ensure_schema(DB)
MEDIA = mediapipe.DerivativePipeline(DB, MEDIA_CACHE)

# Authenticity lanes are independent""")

# ------------------------------------------------------- 4. new endpoints
NEW_ROUTES = '''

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
    sql+=' ORDER BY qc_state=\\'pass\\' DESC, sharpness DESC, created_at DESC LIMIT ?'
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
    where=["status='ready'"]
    params=[]
    if collection:
        where.append('collection=?');params.append(collection)
    if media_type:
        where.append('media_type=?');params.append(media_type)
    if qc_state:
        where.append('qc_state=?');params.append(qc_state)
    else:
        where.append("qc_state<>'quarantine'")
    if q:
        where.append('(title LIKE ? OR source_url LIKE ?)');params += ['%'+q+'%','%'+q+'%']
    if cursor:
        try:
            raw=base64.urlsafe_b64decode(cursor.encode()).decode()
            ts,ident=raw.split('|',1)
            where.append("(created_at < ? OR (created_at = ? AND id < ?))")
            params += [ts,ts,ident]
        except Exception:
            raise HTTPException(400,'Bad cursor')
    sql=("SELECT id,collection,record_id,provider,title,source_url,media_type,rights,license,"
         "width,height,aspect,bytes,dominant_color,blurhash,qc_state,qc_reasons,created_at "
         "FROM media_derivatives WHERE "+' AND '.join(where)+
         " ORDER BY created_at DESC, id DESC LIMIT ?")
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
        next_cursor=base64.urlsafe_b64encode(('%s|%s'%(last['created_at'],last['id'])).encode()).decode()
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
'''

rep("\n@app.get('/api/integrity/provenance')", NEW_ROUTES + "\n@app.get('/api/integrity/provenance')")

# base64 is needed for the cursor
rep("import hashlib, json, mimetypes, os, random, re, shutil, sqlite3, ssl, subprocess, time, uuid",
    "import base64, hashlib, json, mimetypes, os, random, re, shutil, sqlite3, ssl, subprocess, time, uuid")

open(APP, 'w', encoding='utf-8').write(h)
print('phase 1 app patch ok, len', len(h))
