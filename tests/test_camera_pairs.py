from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_spatial_layers_jfk():
 r=client.get('/api/spatial/layers/jfk')
 assert r.status_code==200
 d=r.json()
 assert any(f['properties']['layer']=='contextual' for f in d['features'])
 assert all(f['properties']['evidence'] is False for f in d['features'])
def test_camera_pair_validation():
 base={'event_id':'jfk','title':'Elm Street comparison','historical_source_url':'https://example.org/historic','modern_source_url':'https://example.org/modern'}
 assert client.post('/api/spatial/camera-pairs',json={**base,'latitude':32.77}).status_code==400
 assert client.post('/api/spatial/camera-pairs',json={**base,'bearing_degrees':360}).status_code==400
 assert client.post('/api/spatial/camera-pairs',json={**base,'confidence':'documented'}).status_code==400
 assert client.post('/api/spatial/camera-pairs',json={**base,'historical_source_url':'file:///tmp/a'}).status_code==400
def test_camera_pair_metadata_only():
 base={'event_id':'jfk','title':'Elm Street camera pair','historical_source_url':'https://example.org/historic','modern_source_url':'https://example.org/modern','latitude':32.779,'longitude':-96.808,'confidence':'approximate','historical_authenticity':'recreation'}
 r=client.post('/api/spatial/camera-pairs',json=base)
 assert r.status_code==201,r.text
 assert r.json()['original_downloads']==0
 records=client.get('/api/spatial/camera-pairs/jfk').json()['items']
 assert any(x['id']==r.json()['id'] and x['historical_authenticity']=='recreation' for x in records)
 layers=client.get('/api/spatial/layers/jfk').json()['features']
 assert any(x['properties']['id']==r.json()['id'] and x['properties']['layer']=='camera_pairs' and x['properties']['evidence'] is False for x in layers)
