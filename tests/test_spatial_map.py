from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_jfk_contextual_map():
 r=client.get('/api/spatial/map/jfk')
 assert r.status_code==200
 d=r.json()
 assert d['type']=='FeatureCollection'
 assert len(d['features'])>=3
 assert all(x['properties']['evidence'] is False for x in d['features'])
 assert all(x['properties']['precision'] for x in d['features'] if x['properties']['type']=='contextual_site')
def test_no_invented_other_event_locations():
 r=client.get('/api/spatial/map/uss-liberty')
 assert r.status_code==200
 assert all(x['properties']['type']=='research_lead' for x in r.json()['features'])
def test_unknown_event_map():
 assert client.get('/api/spatial/map/unknown-event').status_code==404
