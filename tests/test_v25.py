from pathlib import Path
from uuid import uuid4
from PIL import Image
from fastapi.testclient import TestClient
from app import app, connect, now

client=TestClient(app)

def test_v25_identity_and_summary():
    assert client.get('/health').json()['version']=='2.9.0'
    assert 'indexed_duplicates' in client.get('/capabilities').json()['endpoints']
    summary=client.get('/api/integrity/summary')
    assert summary.status_code==200
    assert summary.json()['read_only'] is True

def test_local_hash_cache(tmp_path):
    a=tmp_path/'a.png';b=tmp_path/'b.png'
    Image.new('RGB',(40,40),'white').save(a)
    Image.new('RGB',(40,40),'white').save(b)
    ids=[uuid4().hex,uuid4().hex]
    with connect() as c:
        for asset_id,path in zip(ids,(a,b)):
            c.execute('INSERT INTO assets(id,event_id,filename,media_type,file_path,created_at) VALUES(?,?,?,?,?,?)',
                (asset_id,'jfk',path.name,'image',str(path),now()))
    try:
        r=client.post('/api/integrity/reindex-local?limit=1000')
        assert r.status_code==200,r.text
        matches=client.get('/api/integrity/indexed-duplicates?threshold=0&limit=2000')
        assert matches.status_code==200,matches.text
        assert any({p['asset_id_a'],p['asset_id_b']}==set(ids) for p in matches.json()['pairs'])
    finally:
        with connect() as c:
            c.executemany('DELETE FROM visual_hash_cache WHERE asset_id=?',[(i,) for i in ids])
            c.executemany('DELETE FROM assets WHERE id=?',[(i,) for i in ids])
