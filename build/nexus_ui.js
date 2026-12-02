// Nexus workspace: the master research map behind the archive.
let nexusView = 'events', nexusFilter = '', nexusSummary = null, nexusGraph = null;

async function loadNexusSummary(){
  if(!nexusSummary) nexusSummary = await api('/nexus/summary');
  return nexusSummary;
}

function nexusStatCards(){
  const s = nexusSummary;
  if(!s) return '';
  const cards = [
    ['Research events', s.events],
    ['People & entities', s.nodes],
    ['Relationships', s.relationships],
    ['Sourced claims', s.source_claims],
    ['Years covered', (s.year_span||[]).join('–')],
    ['Records located', `${s.tracker_rows_with_a_record||0}/${s.tracker_rows}`],
  ];
  return '<div class="stats">'+cards.map(([k,v])=>`<div class="stat"><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('')+'</div>';
}

async function renderNexus(c, tab){
  nexusView = tab || nexusView;
  const s = await loadNexusSummary();
  c.innerHTML = `<div class="gal-hero">
      <div class="gal-hero-text">
        <div class="eyebrow">WNE / MASTER RESEARCH MAP</div>
        <h1 class="gal-title">Nexus</h1>
        <p class="gal-sub">${s.events} research events · ${s.nodes} people and entities · ${s.relationships} documented connections. Every item is a lead, not a finding.</p>
      </div>
      <div class="gal-actions">
        <button onclick="nav('atlas')">Archive →</button>
      </div>
    </div>
    ${nexusStatCards()}
    <div class="gal-tabs">
      <button class="gal-tab ${nexusView==='events'?'active':''}" onclick="renderNexus(document.getElementById('content'),'events')">Events</button>
      <button class="gal-tab ${nexusView==='graph'?'active':''}" onclick="renderNexus(document.getElementById('content'),'graph')">Connections</button>
      <button class="gal-tab ${nexusView==='claims'?'active':''}" onclick="renderNexus(document.getElementById('content'),'claims')">Sourced claims</button>
      <button class="gal-tab ${nexusView==='tracker'?'active':''}" onclick="renderNexus(document.getElementById('content'),'tracker')">Research tracker</button>
    </div>
    <div id="nexusBody"><div class="notice">Loading…</div></div>`;
  if(nexusView==='events') await nexusEventsTab();
  else if(nexusView==='graph') await nexusGraphTab();
  else if(nexusView==='claims') await nexusClaimsTab();
  else await nexusTrackerTab();
}

async function nexusEventsTab(){
  const body = document.getElementById('nexusBody');
  body.innerHTML = `<div class="filters">
      <input id="nexusSearch" placeholder="Filter events, angles, regions…" value="${esc(nexusFilter)}">
      <select id="nexusRegion"><option value="">All regions</option><option value="US">US</option><option value="International">International</option></select>
      <select id="nexusMapped"><option value="">All</option><option value="yes">Mapped to an archive dossier</option><option value="no">Not yet mapped</option></select>
    </div><div id="nexusEvents"><div class="notice">Loading events…</div></div>`;
  const load = async () => {
    const q = document.getElementById('nexusSearch').value;
    const region = document.getElementById('nexusRegion').value;
    const mapped = document.getElementById('nexusMapped').value;
    const d = await api('/nexus/events?limit=400&mapped='+encodeURIComponent(mapped)+(region?'&region='+encodeURIComponent(region):'')+(q?'&q='+encodeURIComponent(q):''));
    document.getElementById('nexusEvents').innerHTML = d.count? `<div class="nexus-list">${d.events.map(e=>`
        <div class="nexus-row">
          <div class="nexus-year">${e.year||''}</div>
          <div class="nexus-main">
            <div class="nexus-name">${esc(e.name)}${e.wne_event_id?' <span class="badge badge-verified">dossier</span>':''}</div>
            <div class="nexus-angle">${esc(e.angle||'')}</div>
            <div class="nexus-meta">${esc(e.region||'')} · ${esc(e.status||'')} · ${esc(e.evidence_tier||'')}</div>
          </div>
        </div>`).join('')}</div>` : '<div class="empty"><h3>No events match</h3></div>';
  };
  document.getElementById('nexusSearch').oninput = load;
  document.getElementById('nexusRegion').onchange = load;
  document.getElementById('nexusMapped').onchange = load;
  await load();
}

async function nexusGraphTab(){
  const body = document.getElementById('nexusBody');
  body.innerHTML = `<div class="filters"><input id="nexusGraphQ" placeholder="Centre on an event, person or theme (e.g. Iran-Contra, Pollard, AIPAC)"><button id="nexusGraphGo">Show</button></div><div id="nexusGraph"><div class="notice">Loading connections…</div></div>`;
  const load = async () => {
    const q = document.getElementById('nexusGraphQ').value.trim();
    const d = await api('/nexus/graph?limit=160'+(q?'&event='+encodeURIComponent(q):''));
    document.getElementById('nexusGraph').innerHTML = d.edge_count? `
      <div class="nexus-list">${d.edges.map(e=>`
        <div class="nexus-row">
          <div class="nexus-main">
            <div class="nexus-name">${esc(e.from_name||'')} <span class="muted">→</span> ${esc(e.to_name||'')}</div>
            <div class="nexus-angle">${esc(e.description||'')}</div>
            <div class="nexus-meta">${esc(e.theme||'')} · ${esc(e.rel_type||'')}</div>
          </div>
        </div>`).join('')}</div>
      <p class="muted" style="margin-top:12px">${d.node_count} nodes · ${d.edge_count} edges shown. An edge is a research connection, not a proven link.</p>`
      : '<div class="empty"><h3>No connections for that term</h3><p>Try an event name, a person, or a theme.</p></div>';
  };
  document.getElementById('nexusGraphGo').onclick = load;
  document.getElementById('nexusGraphQ').onkeydown = e => { if(e.key==='Enter') load(); };
  await load();
}

async function nexusClaimsTab(){
  const body = document.getElementById('nexusBody');
  const d = await api('/nexus/claims');
  body.innerHTML = d.count? `<div class="nexus-list">${d.claims.map(c=>`
      <div class="nexus-row">
        <div class="nexus-main">
          <div class="nexus-name">${esc(c.subjects||'')}</div>
          <div class="nexus-angle">${esc(c.proposition||'')}</div>
          <div class="nexus-meta">${esc(c.source_name||'')} · <span class="badge badge-reported">${esc(c.evidence_label||'attributed')}</span></div>
          ${c.source_url?`<a href="${esc(c.source_url)}" target="_blank" rel="noopener noreferrer">source ↗</a>`:''}
        </div>
      </div>`).join('')}</div>`
    : '<div class="empty"><h3>No sourced claims</h3></div>';
}

async function nexusTrackerTab(){
  const body = document.getElementById('nexusBody');
  const d = await api('/nexus/tracker?limit=300');
  const rows = d.rows.map(r=>{
    const f = r.flags||{};
    const total = Object.values(f).reduce((a,v)=>a+(parseInt(v,10)||0),0);
    return `<div class="nexus-row">
      <div class="nexus-year">${r.year||''}</div>
      <div class="nexus-main">
        <div class="nexus-name">${esc(r.name||'')}</div>
        <div class="nexus-meta">${esc(r.region||'')} · records located: <b>${total}</b></div>
      </div>
      <span class="badge ${total?'badge-verified':'badge-unverified'}">${total?'has records':'nothing located'}</span>
    </div>`;
  }).join('');
  body.innerHTML = `<p class="muted">${d.count} events tracked. A zero means no primary, official or declassified record has been located yet — that is the work queue.</p><div class="nexus-list">${rows}</div>`;
}
