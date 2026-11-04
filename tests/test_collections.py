from fastapi.testclient import TestClient
from app import app
import app as module
client=TestClient(app)

def test_event_scaffolds_and_jfk_targets():
    for event in client.get('/api/events').json():
        r=client.get(f'/api/events/{event["id"]}/collections')
        assert r.status_code==200,r.text
        assert len(r.json()['collections'])==6
    assert len(client.get('/api/events/jfk/collections').json()['sources'])==25

def test_assign_and_reject_cross_event():
    c=client.post('/api/candidates',json={'event_id':'jfk','title':'Test historic lead','source_url':'https://example.org/wne-test-1'}).json()
    assert client.post('/api/collections/assign',json={'event_id':'uss-liberty','collection_id':'attack-1967','record_type':'candidates','record_id':c['id']}).status_code==404
    r=client.post('/api/collections/assign',json={'event_id':'jfk','collection_id':'1963-11-22','record_type':'candidates','record_id':c['id']})
    assert r.status_code==200,r.text
    data=client.get('/api/events/jfk/collections/1963-11-22/records').json()
    assert any(x['id']==c['id'] for x in data['items'])

def test_scout_no_original_download(monkeypatch):
    def fake(provider,q,limit,page):
        return ([{'title':'JFK historic image','source_url':'https://example.org/scout-jfk-123','preview_url':'https://example.org/thumb.jpg','provider':'loc','media_type':'image'}],False)
    monkeypatch.setattr(module,'search_provider',fake)
    r=client.post('/api/collections/scout',json={'event_id':'jfk','collection_id':'1963-11-22','query':'Dealey Plaza 1963'})
    assert r.status_code==200,r.text
    assert r.json()['original_downloads']==0
    items=[{'event_id':'jfk','title':x['title'],'source_url':x['source_url'],'preview_url':x['preview_url'],'source_name':x['provider']} for x in r.json()['results']]
    saved=client.post('/api/collections/scout/save',json={'event_id':'jfk','collection_id':'1963-11-22','items':items})
    assert saved.status_code==200,saved.text
    assert saved.json()['original_downloads']==0
    assert client.post('/api/collections/scout',json={'event_id':'jfk','collection_id':'wrong','query':'Dealey Plaza 1963'}).status_code==400
