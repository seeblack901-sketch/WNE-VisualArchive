"""Phase 0 guarantees: link health, per-event routing, provider resilience."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
ROOT = Path(__file__).parents[1]

RETIRED_URLS = [
    'https://www.jfk.org/collection-landing/',
    'https://www.clevelandart.org/art/collection',
    'https://tnris.org/',
    'https://dallascityhall.com/government/citysecretary/archives/Pages/default.aspx',
]


def _shipped_text():
    parts = []
    for name in ('app.py', 'static/index.html'):
        p = ROOT / name
        if p.exists():
            parts.append(p.read_text(encoding='utf-8', errors='ignore'))
    for name in ('link_registry.json', 'event_sources.json', 'investigation_atlas.json'):
        p = ROOT / name
        if p.exists():
            parts.append(p.read_text(encoding='utf-8', errors='ignore'))
    return '\n'.join(parts)


def test_retired_dead_links_are_not_shipped_as_live_targets():
    """The four links confirmed dead in 2.8 must not appear as usable targets."""
    shipped = _shipped_text()
    registry = json.loads((ROOT / 'link_registry.json').read_text(encoding='utf-8'))
    retired_urls = {v['url'] for v in registry.get('retired', {}).values()}
    live_urls = {s['url'] for s in registry.get('sources', {}).values()}
    live_urls |= {s.get('search_url') for s in registry.get('sources', {}).values() if s.get('search_url')}
    assert not (retired_urls & live_urls), 'a retired URL is still registered as a live source'
    for url in RETIRED_URLS:
        if url in retired_urls:
            # Allowed only inside the registry's retired ledger, never in application code.
            assert url not in (ROOT / 'app.py').read_text(encoding='utf-8'), f'retired URL in app.py: {url}'
            assert url not in (ROOT / 'static/index.html').read_text(encoding='utf-8'), f'retired URL in UI: {url}'
        else:
            assert url not in shipped, f'retired URL still shipped: {url}'


def test_link_registry_reports_health_and_retirements():
    data = client.get('/api/link-registry').json()
    assert data['schema'] == 'wne.link-registry.v1'
    assert data['sources'], 'registry must not be empty'
    assert data['retired'], 'retired links must stay documented'
    for entry in data['sources']:
        assert entry['health'] in ('live', 'bot_blocked', 'unknown'), entry
        assert entry['url'].startswith('http')
    assert data['health_counts'].get('live', 0) >= 40
    assert all(r['reason'] for r in data['retired'])


def test_every_event_has_its_own_specialist_sources():
    events = client.get('/api/events').json()
    assert len(events) >= 60
    for event in events:
        r = client.get(f"/api/events/{event['id']}/sources")
        assert r.status_code == 200, event['id']
        data = r.json()
        assert data['count'] >= 5, f"{event['id']} has too few specialist sources"
        assert all(s['url'].startswith('http') for s in data['sources'])
        assert all(s['automated'] is False for s in data['sources'])


def test_non_jfk_events_are_not_routed_to_jfk_sources():
    """Regression guard: MLK previously received JFK-only specialist sources."""
    for event_id, forbidden in (
        ('mlk', 'Sixth Floor Museum'),
        ('mlk', 'Dallas Police JFK Collection'),
        ('rfk', 'Dallas Police JFK Collection'),
        ('malcolm-x', 'Dealey Plaza'),
    ):
        plan = client.get(f'/api/events/{event_id}/research-plan').json()
        names = ' | '.join(s['name'] for s in plan['priority_sources'])
        assert forbidden not in names, f'{event_id} routed to {forbidden}'


def test_jfk_still_keeps_its_specialist_routing():
    plan = client.get('/api/events/jfk/research-plan?collection_id=warren').json()
    ids = {s['id'] for s in plan['priority_sources']}
    assert 'nara-jfk' in ids
    assert all(s['automated'] is False for s in plan['priority_sources'])


def test_provider_health_endpoint_reports_reliability_settings():
    data = client.get('/api/providers/health').json()
    assert data['timeout_s'] >= 10, 'timeout must exceed the 7s that caused parallel failures'
    assert data['attempts'] >= 2
    assert data['circuit_threshold'] >= 3
    assert data['circuit_cooldown_s'] >= 30


def test_discovery_reports_partial_catalog_failures_honestly():
    """A failed catalog must be named, not silently dropped."""
    import app as module

    def fake(pid, q, limit, page, event_id=''):
        if pid == 'commons':
            raise module.ProviderError('rate_limited', 'HTTP 429')
        return ([{'id': pid + ':1', 'title': 'Dealey Plaza', 'source_url': 'https://example.org/x',
                  'provider': pid}], False)

    expected = len(module.LIVE_PROVIDERS) + 1   # live providers + smithsonian (demo key fallback)
    original = module.search_provider
    module.search_provider = fake
    try:
        r = client.get('/api/discover', params={'q': 'Dallas', 'provider': 'all'})
        assert r.status_code == 200
        data = r.json()
        assert data['partial'] is True
        assert data['catalogs_requested'] == expected
        assert data['catalogs_ok'] == expected - 1
        failed = [p for p in data['provider_status'] if p['status'] == 'failed']
        assert len(failed) == 1
        assert failed[0]['reason'] == 'rate_limited'
        assert any('partial' in e.lower() for e in data['errors'])
    finally:
        module.search_provider = original


def test_archived_link_recovery_metadata_is_present():
    """Wayback recovery is documented for retired links so users can still reach them."""
    data = client.get('/api/link-registry').json()
    retired = {r['id']: r for r in data['retired']}
    assert 'jfk-collection-landing' in retired
    assert retired['jfk-collection-landing']['wayback_available'] is True
    assert retired['jfk-collection-landing']['replaced_by'] == 'sixth-floor'


def test_featured_boards_are_derived_from_the_atlas_and_never_claim_evidence():
    featured = client.get('/api/featured').json()
    assert featured['count'] >= 8
    for board in featured['featured']:
        assert board['evidence_asset'] is False
        assert 'not archival evidence' in board['image_label'].lower()
        assert board['cover_type'] == 'illustrative_concept_art'


def test_no_duplicate_featured_cover_images():
    """4 of 10 boards sharing one image read as broken; covers must be distinct."""
    featured = client.get('/api/featured').json()['featured']
    images = [b['image'] for b in featured if b.get('image')]
    assert len(images) == len(set(images)), 'featured boards reuse the same cover image'
