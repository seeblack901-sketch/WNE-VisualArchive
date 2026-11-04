from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_atlas_hierarchy_has_real_coverage_and_explicit_scaffolds():
    response = client.get('/api/atlas')
    assert response.status_code == 200
    data = response.json()
    assert data['schema'] == 'wne.visual-archive.atlas.v1'
    assert data['total_events'] >= 60
    groups = {group['id']: group for group in data['groups']}
    assert 'featured' in groups
    assert any(item['id'] == 'jfk' for item in groups['featured']['items'])
    assert all(item['research_status'] == 'catalog_scaffold' for group in data['groups'] for item in group['items'] if item['record_type'] == 'event')
    assert all(item['claim_status'] == 'unassessed' for item in data['research_leads'])

    event_ids = {x['id'] for x in client.get('/api/events').json()}
    atlas_config = __import__('json').loads((__import__('pathlib').Path(__file__).parents[1] / 'investigation_atlas.json').read_text(encoding='utf-8'))
    assert all(event_id in event_ids for group in atlas_config['groups'] for event_id in group['event_ids'])
    assert all(lead_id in {x['id'] for x in atlas_config['research_leads']} for group in atlas_config['groups'] for lead_id in group['research_lead_ids'])


def test_atlas_filters_groups_and_search():
    featured = client.get('/api/atlas', params={'group': 'featured'}).json()
    assert all(x['group_id'] == 'featured' for x in featured['items'])
    query = client.get('/api/atlas', params={'q': 'Russia sanctions'}).json()
    assert any(x['id'] == 'israel-russia-sanctions' for x in query['items'])


def test_featured_dossiers_resolve_and_unranked_is_not_tier_zero():
    featured = client.get('/api/featured').json()['featured']
    assert all(x['evidence_asset'] is False and 'not archival evidence' in x['image_label'].lower() for x in featured)
    for topic in featured:
        assert client.get('/api/dossiers/' + topic['id']).status_code == 200, topic['id']
    incidents = {x['id']: x for x in client.get('/api/incidents').json()}
    assert incidents['truman-recognition']['priority_tier'] is None
    assert incidents['truman-recognition']['featured'] is False
    assert incidents['israel-russia-sanctions']['priority_tier'] == 'Tier 0'


def test_atlas_route_does_not_download_or_promote_claims():
    data = client.get('/api/atlas').json()
    assert data['original_downloads'] == 0
    lead = next(x for x in data['research_leads'] if x['id'] == 'un-resolution-3151g')
    assert lead['status'] == 'research_lead'
    assert lead['claim_status'] == 'unassessed'
