from fastapi.testclient import TestClient
from app import app, JFK_RESEARCH_SOURCES

def test_source_guide_and_identity():
    client=TestClient(app)
    r=client.get('/api/jfk/source-guide')
    assert r.status_code==200
    assert len(r.json()['sources'])>=14
    assert any(x['name']=='Mary Ferrell Foundation' for x in r.json()['sources'])
    assert client.get('/health').json()['version']=='2.9.0'

def test_cache_declarations():
    from app import CATALOG_CACHE_SECONDS
    assert CATALOG_CACHE_SECONDS==600
