from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_jfk_warren_source_routing():
    d=client.get('/api/events/jfk/research-plan?collection_id=warren').json()
    assert d['collection_id']=='warren'
    assert 'Warren' in d['suggested_query']
    assert any(x['id']=='nara-jfk' for x in d['priority_sources'])
    assert all(x['automated'] is False for x in d['priority_sources'])
    assert d['downloads']==0
def test_dealey_sources_are_location_relevant():
    d=client.get('/api/events/jfk/research-plan?collection_id=dealey-then-now').json()
    ids={x['id'] for x in d['priority_sources']}
    assert 'smu' in ids and 'commons-dealey' in ids
    assert 'nara-2025' not in ids
def test_invalid_event():
    assert client.get('/api/events/unknown/research-plan').status_code==404
