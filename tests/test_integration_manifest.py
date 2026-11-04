from fastapi.testclient import TestClient
from app import app

def test_manifest_is_read_only_and_no_auto_downloads():
    response=TestClient(app).get('/api/integration/manifest')
    assert response.status_code==200
    body=response.json()
    assert body['app']=='visual_archive'
    assert body['accepts_automatic_scout_handoff'] is False
    assert body['auto_download_originals'] is False
