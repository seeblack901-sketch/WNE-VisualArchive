// Archive workspace: curated galleries, side index, present mode, case records.
let galleryData = null, galleryView = 'grid', galleryPresentIdx = 0, galleryCurrent = null;

async function loadGalleryIndex(){
  const d = await api('/gallery/events');
  galleryData = d.events || [];
  return galleryData;
}

function gallerySideIndex(){
  if(!galleryData) return '';
  return galleryData.map(e=>`<button class="gal-index-item" data-gal-event="${esc(e.id)}">
      <span class="gal-index-year">${e.year||''}</span>
      <span class="gal-index-name">${esc(e.name)}</span>
      <span class="gal-index-count">${e.photo_count}</span>
    </button>`).join('');
}

async function renderGallery(c, eventId){
  const idx = await loadGalleryIndex();
  if(!eventId) eventId = (idx[0]||{}).id;
  c.innerHTML = `<div class="gal-shell">
    <nav class="gal-index" id="galIndex"><div class="gal-index-title">Archive</div>${gallerySideIndex()}</nav>
    <section class="gal-main" id="galMain"><div class="notice">Loading gallery…</div></section>
  </div>`;
  c.querySelectorAll('.gal-index-item').forEach(b=>b.onclick=()=>renderGallery(c,b.dataset.galEvent));
  if(eventId) await showGallery(eventId);
}

async function showGallery(eventId){
  const main = document.getElementById('galMain');
  if(!main) return;
  main.innerHTML = '<div class="notice">Loading gallery…</div>';
  let g;
  try { g = await api('/gallery/'+encodeURIComponent(eventId)); }
  catch(e){ main.innerHTML = '<div class="notice">Gallery unavailable: '+esc(e.message)+'</div>'; return; }
  galleryCurrent = g;
  document.querySelectorAll('.gal-index-item').forEach(b=>b.classList.toggle('active', b.dataset.galEvent===eventId));

  const photos = g.photos||[];
  const cards = photos.map((p,i)=>`<figure class="gal-card" data-gal-idx="${i}" onclick="openGalleryPhoto(${i})">
      <img loading="lazy" decoding="async" src="${esc(p.thumb)}" alt="${esc(p.caption)}">
      <figcaption><span class="gal-cap">${esc(p.caption)}</span>
        <span class="gal-dims">${p.width}×${p.height} · ${p.megapixels}MP</span></figcaption>
    </figure>`).join('');

  const claims = (g.claims||[]).map(c=>`<div class="gal-case">
      <div class="gal-case-head"><b>${esc(c.statement||'')}</b><span class="badge ${claimBadge(c.status)}">${esc(c.status||'unassessed')}</span></div>
      ${c.origin_ref?`<p class="muted">${esc(c.origin_ref)}</p>`:''}
      ${(c.first_use_year||c.last_use_year)?`<p class="muted2">${c.first_use_year||'?'}–${c.last_use_year||'?'}</p>`:''}
    </div>`).join('');

  const articles = (g.articles||[]).map(a=>`<li><b>${esc(a.title||'')}</b>${a.publication?` <small class="muted">${esc(a.publication)}</small>`:''}${a.source_url?` · <a href="${esc(a.source_url)}" target="_blank" rel="noopener noreferrer">source ↗</a>`:''}</li>`).join('');

  main.innerHTML = `
    <div class="gal-hero">
      <div class="gal-hero-text">
        <div class="eyebrow">${esc(g.category||'')} · ${g.year||''}</div>
        <h1 class="gal-title">${esc(g.name)}</h1>
        <p class="gal-sub">${photos.length} distinct photographs · every frame quality-gated and de-duplicated</p>
      </div>
      <div class="gal-actions">
        <button class="primary" onclick="startPresent()">▶ Present this event</button>
        <button onclick="nav('discover')">Search catalogs ↗</button>
        <button onclick="nav('collections')">Open event workspace →</button>
      </div>
    </div>
    ${photos.length?`<div class="gal-grid">${cards}</div>`:`<div class="empty"><h3>No gallery for this event yet</h3><p>Discovery can pull candidates; nothing has been curated and quality-gated.</p></div>`}
    ${claims?`<h3 class="gal-h3">Case records</h3><div class="gal-cases">${claims}</div>`:''}
    ${articles?`<h3 class="gal-h3">Articles & documents</h3><ul class="gal-articles">${articles}</ul>`:''}`;

  main.querySelectorAll('.gal-card').forEach(f=>{
    f.onmouseenter=()=>{const p=photos[Number(f.dataset.galIdx)];if(p)f.title=p.why||p.caption||''};
  });
}

function claimBadge(status){
  const s=(status||'').toLowerCase();
  if(s.includes('document')||s.includes('confirm')) return 'badge-verified';
  if(s.includes('support')||s.includes('partly')) return 'badge-reported';
  if(s.includes('disput')||s.includes('alleg')) return 'badge-disputed';
  return 'badge-scaffold';
}

function openGalleryPhoto(i){
  const g = galleryCurrent; if(!g) return;
  const p = (g.photos||[])[i]; if(!p) return;
  const box = document.getElementById('lightbox');
  const img = document.getElementById('lightboxImg');
  const meta = document.getElementById('lightboxMeta');
  img.src = p.full || p.thumb;
  img.alt = p.caption || '';
  meta.innerHTML = `<b>${esc(p.caption||'')}</b><br><small>${p.width}×${p.height} · ${p.megapixels} MP · ${esc(p.origin||'archive')}${p.why?' · '+esc(p.why):''}</small>`;
  box.classList.remove('hidden');
  document.body.style.overflow='hidden';
}

function startPresent(){
  const g = galleryCurrent; if(!g || !(g.photos||[]).length) return;
  galleryPresentIdx = 0;
  const p = g.photos[0];
  const img = document.getElementById('lightboxImg');
  const meta = document.getElementById('lightboxMeta');
  img.src = p.full || p.thumb;
  meta.innerHTML = `<b>${esc(p.caption||'')}</b><br><small>${galleryPresentIdx+1} of ${g.photos.length} · ${p.width}×${p.height} · ${esc(p.why||'')}</small>`;
  document.getElementById('lightbox').classList.remove('hidden');
  document.body.style.overflow='hidden';
  document.getElementById('lightbox').onclick = presentStep;
}

function presentStep(e){
  const g = galleryCurrent; if(!g) return;
  const box = document.getElementById('lightbox');
  if(e && e.target && e.target.id!=='lightbox' && !e.target.closest('button') && e.target.tagName==='IMG') return;
  const next = galleryPresentIdx + 1;
  if(next >= (g.photos||[]).length){
    closeLightbox();
    box.onclick = null;
    return;
  }
  galleryPresentIdx = next;
  const p = g.photos[next];
  document.getElementById('lightboxImg').src = p.full || p.thumb;
  document.getElementById('lightboxMeta').innerHTML = `<b>${esc(p.caption||'')}</b><br><small>${next+1} of ${g.photos.length} · ${p.width}×${p.height} · ${esc(p.why||'')}</small>`;
}
