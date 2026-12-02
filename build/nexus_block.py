

# ---- Nexus: the master research map (230 events, 93 nodes, 47 relationships) ----
# Imported from the WNE nexus workbook. Every event carries a status and an
# evidence tier so nothing reads as established when it is not.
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
