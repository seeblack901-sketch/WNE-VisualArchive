from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_status_reports_running_version_and_source_policy():
 r=client.get('/api/system/status');assert r.status_code==200
 d=r.json();assert d['version']==app.version
 assert d['original_media_auto_download'] is False
 assert 'aic' in d['excluded_default_catalogs']
 assert 'assets' in d['counts']
def test_jfk_research_plan_preserved():
 r=client.get('/api/events/jfk/research-plan?collection_id=warren')
 assert r.status_code==200
 assert any(x['id']=='nara-jfk' for x in r.json()['priority_sources'])
