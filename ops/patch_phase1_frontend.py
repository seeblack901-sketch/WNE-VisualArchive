"""Phase 1 frontend patch: render local derivatives in the discovery grid.

The discovery grid currently drops the raw remote preview_url straight into
an <img>. That means native-resolution remote loads (380KB LOC scans, 4MB
Commons originals), no width/height so guaranteed CLS, and broken images
wherever a provider URL 403s or 404s.

This patch:
  - fetches the built derivative set once per discovery render
  - renders local /deriv/.../640.webp instead of the remote URL
  - gives every image intrinsic width/height (no CLS)
  - falls back to a typographic card when there is no usable derivative
  - keeps the remote URL in the inspector for provenance

Only the discovery grid is touched. The theme work is Phase 3 and is a
separate patch on purpose: theming before the images are right just makes
the emptiness look intentional.
"""

INDEX = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\va_index_working.html'

h = open(INDEX, encoding='utf-8').read()


def rep(old, new, count=1):
    global h
    assert old in h, 'NOT FOUND: ' + old[:120]
    h = h.replace(old, new, count)


# ---------------------------------------------------------------- 1. state
rep("state.page='discover';",
    "state.page='discover';\n"
    "// Phase 1: locally built derivatives keyed by catalog record id.\n"
    "// Map record id -> {url,width,height,dominant,blurhash,qc,files}\n"
    "let derivativeMap={};let derivativeLoaded=false;")

# ------------------------------------------------- 2. load derivative index
rep("function initDiscoveryScroll(){/* Manual pagination avoids costly automatic archive queries and unexpected waits. */}",
    """function initDiscoveryScroll(){/* Manual pagination avoids costly automatic archive queries and unexpected waits. */}

/* Phase 1: load the built derivative index once, then render local images. */
async function loadDerivatives(){
  if(derivativeLoaded)return;
  try{
    const r=await api('/media/derivatives?limit=500');
    const map={};
    for(const d of (r.items||[])){
      if(d.status!=='ready')continue;
      if(d.qc_state==='quarantine')continue;
      const files=(d.files||[]).filter(f=>f.format==='webp');
      if(!files.length)continue;
      const pick=files.find(f=>f.width===640)||files.find(f=>f.width===320)||files[0];
      const small=files.find(f=>f.width===320);
      map[d.record_id]={
        url:pick.url,width:d.width,height:d.height,
        small:small?small.url:pick.url,
        dominant:d.dominant_color||'#16191d',blurhash:d.blurhash||'',
        qc:d.qc_state,reasons:d.qc_reasons||[],
        media:d.media_type||'image',provider:d.provider,title:d.title,
        source:d.source_url,rights:d.rights,files:files
      };
    }
    derivativeMap=map;derivativeLoaded=true;
  }catch(e){derivativeMap={};}
}

/* The image to render for a discovery result: local derivative if we have
   one, else nothing (a typographic card is better than a broken image). */
function derivativeFor(x){
  if(!x)return null;
  const d=derivativeMap[x.id];
  if(!d)return null;
  return d;
}

function derivativeCard(d,x){
  if(!d)return '<span style="font-size:2rem">\\u2014</span>';
  const ratio=d.width&&d.height?('padding-bottom:'+Math.round((d.height/d.width)*100)+'%'):'';
  const warn=d.qc==='warn'?'<span class="badge badge-reported">source-limited</span>':'';
  const poster=d.media==='video'?'<span class="badge badge-unverified">video poster</span>':'';
  return '<div style="position:relative;background:'+d.dominant+';width:100%">'+
    '<img loading="lazy" decoding="async" src="'+d.small+'" '+
    'srcset="'+d.small+' 320w, '+d.url+' 640w" sizes="(max-width:700px) 100vw, 33vw" '+
    'width="'+d.width+'" height="'+d.height+'" '+
    'alt="'+esc(d.title||x.title||'Archival image')+'" '+
    'style="width:100%;height:auto;display:block;object-fit:cover;">'+
    (warn||poster)+'</div>';
}""")

# --------------------------------------------- 3. grid renders local images
rep("""${(() => { const hero = discoveryResults.find(x=>x.preview_url); const heroHtml = hero ? `<section class="hero"><img loading="eager" decoding="async" referrerpolicy="no-referrer" src="${esc(hero.preview_url)}" alt="Lead preview">""",
    """${(() => { const heroItem=discoveryResults.map(x=>derivativeFor(x)).find(Boolean); const hero=heroItem?null:discoveryResults.find(x=>x.preview_url); const heroSrc=heroItem?heroItem.url:(hero?hero.preview_url:''); const heroAlt=heroItem?(heroItem.title||'Archival image'):'Lead preview'; const heroHtml = heroSrc ? `<section class="hero"><img loading="eager" decoding="async" referrerpolicy="no-referrer" src="${esc(heroSrc)}" alt="${esc(heroAlt)}" width="1200" height="800" style="width:100%;height:auto;object-fit:cover">""")

# Grid cards: replace the raw remote img with the derivative card.
rep("""${x.preview_url?`<img loading="lazy" decoding="async" fetchpriority="low" referrerpolicy="no-referrer" src="${esc(x.preview_url)}" alt="Catalog preview" style="height:auto">`:'<span style="font-size:2rem">\u25a7</span>'}""",
    """${derivativeCard(derivativeFor(x),x)}""")

# ------------------------------------------------- 4. load before rendering
rep("""function renderDiscovery(c){
 c.innerHTML=`<div class="eyebrow">WNE / VISUAL ARC""",
    """async function renderDiscovery(c){
 await loadDerivatives();
 c.innerHTML=`<div class="eyebrow">WNE / VISUAL ARC""")

open(INDEX, 'w', encoding='utf-8').write(h)
print('phase 1 frontend patch ok, len', len(h))
