"""Tests for the live source connectors (parsing + config; no network calls)."""
import connectors
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_parse_openverse_builds_entries_and_skips_bad_urls():
    data = {"results": [
        {"id": "abc", "title": "Dealey Plaza", "foreign_landing_url": "https://www.flickr.com/photos/x/1",
         "thumbnail": "https://api.openverse.org/v1/images/abc/thumb/", "license": "by-sa",
         "license_version": "2.0", "source": "flickr", "creator": "someone"},
        {"id": "bad", "title": "no url", "foreign_landing_url": "", "thumbnail": ""},
    ]}
    out = connectors.parse_openverse(data)
    assert len(out) == 1
    e = out[0]
    assert e["id"] == "openverse:abc" and e["provider"] == "Openverse (Creative Commons)"
    assert e["source_url"] == "https://www.flickr.com/photos/x/1"
    assert "by-sa" in e["license"] and "flickr" in e["license"]
    assert e["creator"] == "someone"
    assert e["rights"] == "unknown"


def test_parse_commons_pages_reads_imageinfo_and_strips_html():
    data = {"query": {"pages": [{
        "pageid": 42, "title": "File:Dealey Plaza 1963.jpg",
        "imageinfo": [{
            "thumburl": "https://upload.wikimedia.org/thumb/x.jpg", "descriptionurl": "https://commons.wikimedia.org/wiki/File:Dealey_Plaza_1963.jpg",
            "extmetadata": {
                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                "Artist": {"value": "<a href='#'>Photographer</a> &amp; others"},
                "DateTimeOriginal": {"value": "1963-11-22"},
            }}]}]}}
    out = connectors.parse_commons_pages(data)
    assert len(out) == 1
    e = out[0]
    assert e["title"] == "Dealey Plaza 1963.jpg"
    assert e["license"] == "CC BY-SA 4.0"
    assert e["creator"] == "Photographer & others"
    assert e["captured_at"] == "1963-11-22"
    assert e["id"] == "commons:42"


def test_parse_locpictures_skips_not_digitized_placeholders():
    data = {"results": [
        {"pk": 1, "title": "Not digitized", "image": {"full": "https://www.loc.gov/pictures/static/images/item/500x500_notdigitized.png"},
         "links": {"item": "https://www.loc.gov/pictures/item/1/"}},
        {"pk": 2, "title": "Real photo", "image": {"full": "https://tile.loc.gov/storage-services/service/pnp/x.jpg"},
         "links": {"item": "https://www.loc.gov/pictures/item/2/"}, "creator": "Photographer",
         "created_published_date": "1963"},
    ]}
    out = connectors.parse_locpictures(data)
    assert len(out) == 1
    assert out[0]["title"] == "Real photo"
    assert out[0]["provider"] == "LOC Prints & Photographs"
    assert out[0]["source_url"].endswith("/item/2/")


def test_parse_smithsonian_requires_online_media():
    data = {"response": {"rows": [
        {"id": "a", "title": "No media", "content": {"descriptiveNonRepeating": {"online_media": {"media": []}}}},
        {"id": "b", "title": "Has media", "content": {"descriptiveNonRepeating": {
            "record_link": "https://www.si.edu/object/b",
            "online_media": {"media": [{"thumbnail": "https://ids.si.edu/x.jpg", "usage": {"access": "CC0"}}]}}}},
    ]}}
    out = connectors.parse_smithsonian(data)
    assert len(out) == 1
    assert out[0]["id"] == "smithsonian:b" and out[0]["license"] == "CC0"


def test_parse_flickr_returns_feed_items():
    data = {"items": [{"title": "Grassy Knoll", "link": "https://www.flickr.com/photos/x/1/",
                       "media": {"m": "https://live.staticflickr.com/x_m.jpg"}, "author": "someone", "date_taken": "2026-01-01"}]}
    out = connectors.parse_flickr(data)
    assert len(out) == 1 and out[0]["provider"] == "Flickr public feed"
    assert out[0]["preview_url"].endswith("x_m.jpg")


def test_commons_search_falls_back_to_curated_categories_when_rate_limited(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("429 rate limited")

    monkeypatch.setattr(connectors, "fetch_json", boom)
    monkeypatch.setattr(connectors, "commons_category",
                        lambda cat, limit=24, thumb_width=1280: ([{
                            "id": "commons:1", "provider": "Wikimedia Commons", "title": "x",
                            "source_url": "https://commons.wikimedia.org/wiki/File:X.jpg", "preview_url": "https://upload.wikimedia.org/x.jpg",
                            "media_type": "image", "creator": "", "captured_at": "", "rights": "unknown",
                            "license": "CC BY-SA 4.0", "notes": "n"}], True))
    out, more = connectors.search_commons("JFK Dallas 1963", 8, 1, event_id="jfk")
    assert len(out) == 1 and more is True
    assert "rate limited" in out[0]["notes"]


def test_commons_categories_config_has_verified_entries():
    cats = client.get("/api/commons/categories", params={"event_id": "jfk"}).json()
    names = [c["category"] for c in cats["categories"]]
    assert "Category:Dealey Plaza" in names
    assert "Category:Assassination of John F. Kennedy" in names
    assert all(c["category"].startswith("Category:") for c in cats["categories"])
    assert connectors.commons_categories_for("nope") == []


def test_commons_category_rejects_non_category_title():
    assert client.get("/api/commons/category", params={"title": "Dealey Plaza"}).status_code == 400
    assert client.post("/api/commons/harvest", json={"event_id": "no-event", "category": "Category:Dealey Plaza"}).status_code == 404
    assert client.post("/api/commons/harvest", json={"event_id": "jfk", "category": "Dealey Plaza"}).status_code == 400


def test_discovery_providers_include_new_live_sources():
    providers = {p["id"]: p for p in client.get("/api/discover/providers").json()}
    for pid in ("loc", "locpictures", "commons", "openverse", "flickr", "internetarchive"):
        assert providers[pid]["active"] is True, pid
    assert providers["nara"]["active"] is False
