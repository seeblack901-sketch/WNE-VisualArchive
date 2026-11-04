"""v3.0 text-layer ingestion tests. All network calls are monkeypatched; no live HTTP."""
import app as app_module
from app import app, ProviderError
from fastapi.testclient import TestClient

client = TestClient(app)

WIKI_JFK = {"query": {"pages": {"111": {
    "title": "Assassination of John F. Kennedy",
    "fullurl": "https://en.wikipedia.org/wiki/Assassination_of_John_F._Kennedy",
    "extract": "The assassination of John F. Kennedy occurred in Dallas. The Warren Commission investigated the events in Dealey Plaza. " * 12}}}}

WIKI_MISSING = {"query": {"pages": {"-1": {"title": "No Such Page", "missing": True}}}}

QUOTE_JFK = {"query": {"pages": {"222": {
    "title": "John F. Kennedy",
    "extract": "Quotes\n* Short\n\"Ask not what your country can do for you, ask what you can do for your country and your fellow citizens.\"\n* ok\n"}}}}

OPENALEX_JFK = {"results": [{
    "display_name": "Test Work on the Warren Commission",
    "doi": "https://doi.org/10.1234/test-jfk",
    "id": "https://openalex.org/W999",
    "publication_year": 1998, "publication_date": "1998-05-01",
    "authorships": [{"author": {"display_name": "Jane Doe"}}],
    "primary_location": {"source": {"display_name": "Test Journal"}},
    "abstract_inverted_index": {"The": [0], "Warren": [1], "Commission": [2], "report": [3],
        "concluded": [4], "that": [5], "Oswald": [6], "acted": [7], "alone": [8],
        "in": [9], "the": [10], "assassination": [11], "of": [12], "Kennedy": [13]}}]}

GDELT_JFK = {"articles": [
    {"title": "JFK files released to public", "url": "https://example.com/jfk-files-1",
     "seendate": "20240115T120000", "domain": "example.com"}]}

IA_JFK = {"response": {"docs": [
    {"identifier": "jfk-test-item", "title": "JFK Test Recording",
     "description": "A detailed description of this test recording about the Warren Commission hearings and related events in Dallas Texas.",
     "creator": "Test Archive", "year": "1964"}]}}


def fake_fetch(url):
    if 'en.wikipedia.org' in url:
        return dict(WIKI_JFK) if 'NoSuchPage' not in url else dict(WIKI_MISSING)
    if 'en.wikiquote.org' in url:
        return dict(QUOTE_JFK)
    if 'api.openalex.org' in url:
        return dict(OPENALEX_JFK)
    if 'gdeltproject.org' in url:
        return dict(GDELT_JFK)
    if 'archive.org' in url:
        return dict(IA_JFK)
    raise AssertionError('unexpected url ' + url)


def test_ingest_wikipedia(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    r = client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'wikipedia',
        'titles': ['Assassination of John F. Kennedy'], 'limit': 5})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d['ingested'] == 1 and d['existing'] == 0 and d['errors'] == []
    assert d['original_downloads'] == 0


def test_ingest_dedupe(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    body = {'event_id': 'jfk', 'source': 'wikipedia', 'titles': ['Assassination of John F. Kennedy'], 'limit': 5}
    first = client.post('/api/text/ingest', json=body).json()
    second = client.post('/api/text/ingest', json=body).json()
    assert first['ingested'] + first['existing'] >= 1
    assert second['ingested'] == 0 and second['existing'] >= 1


def test_ingest_validation():
    assert client.post('/api/text/ingest', json={'event_id': 'nope', 'source': 'wikipedia', 'titles': ['X']}).status_code == 400
    assert client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'bogus'}).status_code == 400
    assert client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'wikipedia', 'titles': []}).status_code == 400
    assert client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'gdelt'}).status_code == 400


def test_ingest_wikiquote_quotes(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    r = client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'wikiquote',
        'titles': ['John F. Kennedy'], 'limit': 2})
    assert r.status_code == 200, r.text
    kinds = [i['kind'] for i in r.json()['items']]
    assert 'quote' in kinds


def test_ingest_openalex_gdelt_ia(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    for source, body in [('openalex', {'event_id': 'jfk', 'source': 'openalex', 'query': 'Kennedy assassination', 'limit': 10}),
                         ('gdelt', {'event_id': 'jfk', 'source': 'gdelt', 'query': 'Kennedy assassination', 'limit': 5}),
                         ('internetarchive', {'event_id': 'jfk', 'source': 'internetarchive', 'query': 'Kennedy assassination', 'limit': 5})]:
        r = client.post('/api/text/ingest', json=body)
        assert r.status_code == 200, (source, r.text)
        assert r.json()['ingested'] >= 1, source


def test_provider_failure_counted(monkeypatch):
    def boom(url):
        raise ProviderError('unreachable', 'simulated')
    monkeypatch.setattr(app_module, 'fetch_catalog', boom)
    r = client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'gdelt', 'query': 'x', 'limit': 5})
    assert r.status_code == 200
    assert r.json()['ingested'] == 0 and len(r.json()['errors']) == 1


def test_text_search_finds_ingested(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'wikipedia',
        'titles': ['Assassination of John F. Kennedy'], 'limit': 5})
    r = client.get('/api/text/search', params={'q': 'Warren Commission', 'type': 'articles'})
    assert r.status_code == 200
    assert r.json()['count'] >= 1


def test_phrase_timeline(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'openalex',
        'query': 'Kennedy assassination', 'limit': 10})
    r = client.get('/api/phrase-timeline', params={'phrase': 'Warren', 'date_from': 1990, 'date_to': 2030})
    assert r.status_code == 200
    d = r.json()
    assert d['total'] >= 1
    assert any(b['year'] == 1998 for b in d['buckets'])
    short = client.get('/api/phrase-timeline', params={'phrase': 'x'})
    assert short.status_code == 200 and short.json()['total'] == 0


def test_claim_lifecycle(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    r = client.post('/api/text/claims', json={'event_id': 'jfk',
        'statement': 'The Warren Test Claim states Oswald acted alone in Dallas.',
        'origin_ref': 'Test Suite', 'confidence': 0.5})
    assert r.status_code == 200
    assert r.json()['status'] == 'unassessed'
    found = client.get('/api/text/search', params={'q': 'Warren Test Claim', 'type': 'claims'}).json()
    assert found['count'] >= 1
    assert client.post('/api/text/claims', json={'event_id': 'nope', 'statement': 'This statement is long enough to pass validation.'}).status_code == 400


def test_unified_search_includes_text(monkeypatch):
    monkeypatch.setattr(app_module, 'fetch_catalog', fake_fetch)
    client.post('/api/text/ingest', json={'event_id': 'jfk', 'source': 'wikipedia',
        'titles': ['Assassination of John F. Kennedy'], 'limit': 5})
    r = client.get('/api/search', params={'q': 'Kennedy'})
    assert r.status_code == 200
    assert len(r.json().get('text', [])) >= 1
