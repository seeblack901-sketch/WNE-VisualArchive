"""API tests for contact sheets, OCR, event readiness and inbound social leads."""
import pytest
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_job_kinds_reports_tool_availability():
    d = client.get("/api/jobs/kinds").json()
    kinds = {k["kind"] for k in d["kinds"]}
    assert {"contact_sheet", "ocr", "video_probe", "video_keyframes"} <= kinds
    assert isinstance(d["ffmpeg"], bool) and isinstance(d["tesseract"], bool)


def test_contact_sheet_created_listed_and_deleted():
    r = client.post("/api/contact-sheets", json={"event_id": "jfk", "run_now": 1})
    assert r.status_code == 200, r.text
    j = r.json()
    res = j["result"]
    assert res and res["count"] > 0 and res["width"] > 100
    assert j["job"]["status"] == "done"
    f = client.get(res["url"])
    assert f.status_code == 200 and len(f.content) > 5000
    lst = client.get("/api/contact-sheets", params={"event_id": "jfk"}).json()
    assert any(s["id"] == res["id"] for s in lst["sheets"])
    got = client.get(f"/api/contact-sheets/{res['id']}").json()
    assert isinstance(got["captions"], list) and len(got["captions"]) == res["count"]
    assert client.delete(f"/api/contact-sheets/{res['id']}").status_code == 200
    assert client.get(f"/api/contact-sheets/{res['id']}").status_code == 404


def test_contact_sheet_unknown_event_is_404():
    r = client.post("/api/contact-sheets", json={"event_id": "no-such-event", "run_now": 1})
    assert r.status_code == 404


def test_readiness_report_shape_and_unknown_event():
    r = client.get("/api/events/jfk/readiness")
    assert r.status_code == 200
    d = r.json()
    assert d["event_id"] == "jfk"
    assert d["dimensions_total"] == 11
    assert d["level"] in ("empty", "seed", "developing", "substantial", "deep")
    keys = {x["key"] for x in d["dimensions"]}
    assert "photographs" in keys and "documents" in keys and "videos" in keys
    assert client.get("/api/events/nope/readiness").status_code == 404


def test_ocr_endpoint_validates_source():
    r = client.post("/api/ocr", json={"source": "app.py", "run_now": 1})
    assert r.status_code == 400
    r = client.post("/api/ocr", json={"source": "static/gallery/../../app.py", "run_now": 1})
    assert r.status_code == 400


def test_ocr_endpoint_runs_when_tesseract_present():
    import processing
    if not processing.tesseract_available():
        pytest.skip("tesseract not installed")
    picks = client.get("/api/desk/sources", params={"limit": 1}).json()["sources"]
    src = picks[0]["source"]  # a gallery image
    r = client.post("/api/ocr", json={"source": src, "run_now": 1})
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    assert res and res["engine"] == "tesseract"
    assert client.get(f"/api/ocr/{res['id']}").status_code == 200


def test_inbound_social_lead_saved_and_deduplicated():
    batch = {
        "source": "social-media-hunter",
        "event_id": "jfk",
        "requester": "pytest",
        "items": [{
            "title": "Test post about newly released JFK files",
            "source_url": "https://x.com/example_researcher/status/1900000000000000001",
            "preview_url": "https://pbs.twimg.com/media/test-preview.jpg",
            "media_type": "image",
            "creator": "@example_researcher",
            "captured_at": "2026-12-30T00:00:00Z",
            "rights": "unknown",
            "notes": "Screenshot of a post; verify before use.",
        }],
    }
    r1 = client.post("/api/leads/inbound", json=batch).json()
    assert r1["saved"] == 1 and r1["existing"] == 0 and r1["rejected"] == 0
    assert r1["original_downloads"] == 0
    r2 = client.post("/api/leads/inbound", json=batch).json()
    assert r2["saved"] == 0 and r2["existing"] == 1
    cand = client.get("/api/candidates", params={"event_id": "jfk"}).json()
    row = next(x for x in cand if x["id"] == r1["candidate_ids"][0])
    assert row["source_name"] == "social-media-hunter"
    assert row["preview_url"].endswith("test-preview.jpg")
    assert row["rights"] == "unknown"
    assert row["status"] == "discovered"
    assert row["source_url"].startswith("https://x.com/")


def test_inbound_lead_rejects_unknown_source_and_bad_media_type():
    bad = {"source": "nope", "event_id": "jfk", "items": [{"title": "x", "source_url": "https://x.com/a/status/1"}]}
    assert client.post("/api/leads/inbound", json=bad).status_code == 400
    bad2 = {"source": "social-media-hunter", "event_id": "jfk",
            "items": [{"title": "x", "source_url": "https://x.com/a/status/1", "media_type": "audio"}]}
    assert client.post("/api/leads/inbound", json=bad2).status_code == 400
