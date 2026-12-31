from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_seed():
    e=client.get('/api/events'); assert e.status_code==200; assert len(e.json())>=17
    s=client.get('/api/sources'); assert s.status_code==200; assert len(s.json())>=19
def test_gallery_and_security():
    assert client.get('/api/assets').status_code==200
    assert client.get('/api/thumb/../app.py').status_code in (400,404)
def test_upload_and_export():
    b=b'hello fake pdf\n'
    r=client.post('/api/assets/upload',data={'event_id':'jfk','source_name':'Test only'},files={'file':('sample.pdf',b,'application/pdf')})
    assert r.status_code==200,r.text
    aid=r.json()['id']; assert client.get('/api/assets/'+aid).json()['sha256']==r.json()['sha256']
    assert client.patch('/api/assets/'+aid,json={'rights':'restricted','verification':'disputed'}).status_code==200
    assert 'rights: "restricted"' in client.get('/api/assets/'+aid+'/obsidian').text
    assert client.get('/api/assets/'+aid+'/download').content==b

def test_candidate_review_does_not_download():
    data={'event_id':'jfk','title':'Archive lead','source_url':'https://example.org/archive/123','media_type':'video'}
    r=client.post('/api/candidates',json=data)
    assert r.status_code==200,r.text
    cid=r.json()['id']
    assert client.get('/api/candidates').status_code==200
    approved=client.post('/api/candidates/decision',json={'ids':[cid],'decision':'approve'})
    assert approved.status_code==200
    assert approved.json()['remote_downloads_started']==0
    manifest=client.get('/api/candidates/manifest').json()
    assert any(x['id']==cid for x in manifest['items'])
    assert client.post('/api/candidates',json={**data,'source_url':'file:///etc/passwd'}).status_code==400
    assert client.post('/api/candidates/decision',json={'ids':['missing'],'decision':'approve'}).status_code==404

def test_scan_requires_explicit_allowlist():
    from pathlib import Path
    r=client.post('/api/local-index/scan',json={'root':str(Path(__file__).parent)})
    assert r.status_code==403

def test_live_discovery_catalogs_without_original_download(monkeypatch):
    import app as module
    loc_entry={'id':'loc:123','provider':'Library of Congress','title':'Historic photo','source_url':'https://www.loc.gov/item/123/',
               'preview_url':'https://tile.loc.gov/preview.jpg','media_type':'image','creator':'','captured_at':'1963',
               'rights':'unknown','license':'','notes':''}
    commons_entry={'id':'commons:42','provider':'Wikimedia Commons','title':'Archive.jpg',
                   'source_url':'https://commons.wikimedia.org/wiki/File:Archive.jpg','preview_url':'https://upload.wikimedia.org/thumb.jpg',
                   'media_type':'image','creator':'','captured_at':'','rights':'unknown','license':'CC BY-SA','notes':''}
    monkeypatch.setattr(module.connmod,'search_loc',lambda *a,**k:([loc_entry],False))
    monkeypatch.setattr(module.connmod,'search_commons',lambda *a,**k:([commons_entry],False))
    for name in ('search_openverse','search_flickr','search_locpictures','search_smithsonian'):
        monkeypatch.setattr(module.connmod,name,lambda *a,**k:([],False))
    def mock_fetch(url):
        return {}
    monkeypatch.setattr(module,'fetch_catalog',mock_fetch)
    r=client.get('/api/discover',params={'q':'Dallas','provider':'all'})
    assert r.status_code==200,r.text
    assert len(r.json()['results'])==2
    assert r.json()['original_downloads']==0
    batch={'event_id':'jfk','items':[{'event_id':'jfk','title':x['title'],'source_url':x['source_url'],'preview_url':x['preview_url'],'source_name':x['provider']} for x in r.json()['results']]}
    saved=client.post('/api/discover/save',json=batch)
    assert saved.status_code==200,saved.text
    assert saved.json()['original_downloads']==0
    assert client.get('/api/discover?q=a').status_code==400


def test_archive_map_has_event_and_key_inventory():
    r=client.get('/api/archive-map')
    assert r.status_code == 200
    data=r.json()
    assert len(data['events']) >= 20
    assert len(data['sources']) >= 40
    assert any(e['id']=='uss-liberty' and len(e['archives']) >= 20 for e in data['events'])
    assert all('configured' in k for k in data['api_keys'])


def test_authenticity_lanes_and_provenance():
    r=client.post('/api/candidates',json={'event_id':'jfk','title':'Synthetic recreation','source_url':'https://example.org/recreation-98765'})
    assert r.status_code==200,r.text
    cid=r.json()['id']
    path=f'/api/authenticity/candidates/{cid}'
    assert client.patch(path,json={'lane':'archive'}).status_code==400
    assert client.patch(path,json={'lane':'recreation'}).status_code==400
    good=client.patch(path,json={'lane':'recreation','recreation_kind':'composite','basis':'Composite credited by producer'})
    assert good.status_code==200,good.text
    d=client.get('/api/authenticity',params={'lane':'recreation'}).json()
    assert any(x['id']==cid and x['recreation_kind']=='composite' for x in d['items'])
    assert client.patch(path,json={'lane':'archive','basis':'Museum original negative and catalog record'}).status_code==200
    d=client.get('/api/authenticity',params={'lane':'archive'}).json()
    assert any(x['id']==cid for x in d['items'])
    assert client.get('/api/authenticity?lane=bogus').status_code==400

def test_parallel_collection_scout_deduplicates_and_keeps_failures_visible(monkeypatch):
    import app as module
    def fake(pid,q,limit,page):
        if pid=='commons':raise RuntimeError('catalog unavailable')
        if pid=='loc':return ([{'title':'Dealey Plaza','source_url':'https://www.example.org/item/1?utm_source=test','provider':'LOC','preview_url':'https://example.org/preview.jpg'}],False)
        return ([{'title':'Dealey Plaza','source_url':'http://example.org/item/1','provider':'Archive'}],False)
    monkeypatch.setattr(module,'search_provider',fake)
    r=client.post('/api/collections/scout/multi',json={'event_id':'jfk','collection_id':'1963-11-22','query':'Dealey Plaza','providers':['loc','commons','internetarchive']})
    assert r.status_code==200,r.text
    data=r.json()
    assert data['original_downloads']==0
    assert data['providers']['commons']['status']=='failed'
    assert data['unique_results']==1
    assert data['results'][0]['authenticity_lane']=='unverified'
    assert client.post('/api/collections/scout/multi',json={'event_id':'jfk','collection_id':'invalid','query':'Dealey Plaza'}).status_code==400


def test_jfk_and_event_baseline_and_coverage():
    r=client.get('/api/events/jfk/collections')
    assert r.status_code==200
    data=r.json()
    assert len(data['collections'])==6
    assert len(data['sources'])>=25
    assert all('asset_count' in c for c in data['collections'])
    for event in client.get('/api/events').json():
        x=client.get('/api/events/'+event['id']+'/collections')
        assert x.status_code==200,(event,x.text)
        assert len(x.json()['collections'])==6
    c=client.get('/api/events/jfk/collections/coverage')
    assert c.status_code==200
    assert len(c.json()['collections'])==6

def test_triage_review_and_manifest():
    data={'event_id':'jfk','title':'Elm Street motorcade spectators','source_url':'https://example.org/v13-triage-unique'}
    r=client.post('/api/candidates',json=data)
    assert r.status_code==200,r.text
    cid=r.json()['id']
    q=client.get('/api/events/jfk/triage').json()
    assert any(x['id']==cid for x in q['items'])
    assert client.post('/api/events/triage/assign',json={'event_id':'jfk','assignments':[{'record_type':'candidates','record_id':cid,'collection_id':'not-a-group'}]}).status_code==400
    saved=client.post('/api/events/triage/assign',json={'event_id':'jfk','assignments':[{'record_type':'candidates','record_id':cid,'collection_id':'1963-11-22'}]})
    assert saved.status_code==200,saved.text
    assert saved.json()['original_downloads']==0
    assert saved.json()['authenticity_changes']==0
    manifest=client.get('/api/events/jfk/collections/manifest').json()
    assert manifest['original_files_embedded'] is False
    assert any(x['id']==cid and x['authenticity_lane']=='unverified' for g in manifest['collections'] for x in g['records'])
    assert not any(x['id']==cid for x in client.get('/api/events/jfk/triage').json()['items'])
