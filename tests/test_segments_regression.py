"""Regression guards for the segment/discovery interaction and the nexus import."""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as app_module
from app import app, connect

client = TestClient(app)
ROOT = Path(app_module.ROOT)


def test_discover_never_500s_on_category_segment_events():
    """discover used to validate collection_id against the old baseline keys and
    pick a collection the event did not have, which made _intent raise
    StopIteration and returned HTTP 500 for every category-segment event."""
    for event_id in ("pollard", "numec", "gwot", "government-influence", "media-influence"):
        r = client.get("/api/discover", params={
            "q": "historical photographs", "provider": "smart", "limit": 4,
            "page": 1, "event_id": event_id, "min_score": 0.1})
        assert r.status_code == 200, f"{event_id}: {r.status_code} {r.text[:200]}"


def test_every_event_has_six_segments():
    events = client.get("/api/events").json()
    assert len(events) >= 60
    for e in events:
        s = client.get(f"/api/events/{e['id']}/segments").json()
        assert s["count"] == 6, f"{e['id']} has {s['count']} segments"
        ids = [x["id"] for x in s["segments"]]
        assert len(set(ids)) == 6, f"{e['id']} has duplicate segment ids"


def test_pre_existing_segment_ids_are_stable():
    """These ids are referenced by stored memberships and by other WNE services."""
    for event_id, expected in (
        ("jfk", ["1963-11-22", "dealey-then-now", "warren", "fbi-secret-service",
                 "church-hsca", "journalists-artists"]),
        ("uss-liberty", ["attack-1967", "ship-then-now", "naval-inquiry",
                         "agencies-diplomacy", "congressional", "crew-media"]),
        ("mlk", ["memphis-1968", "lorraine-now", "investigation", "fbi-records",
                 "later-reviews", "press-civil-rights"]),
        ("israel-1948", ["1947-1949", "places-then-now", "un-records",
                         "national-archives", "subsequent-research", "journalists-communities"]),
    ):
        s = client.get(f"/api/events/{event_id}/segments").json()
        assert [x["id"] for x in s["segments"]] == expected, event_id


def test_intent_is_defensive():
    """_intent must not raise StopIteration for an unknown collection id."""
    intent, positive, negative = app_module._intent("pollard", "no-such-collection", "test")
    assert intent
    assert isinstance(positive, tuple)


def test_nexus_is_imported():
    s = client.get("/api/nexus/summary").json()
    assert s["events"] >= 200
    assert s["nodes"] >= 90
    assert s["relationships"] >= 40
    assert s["source_claims"] >= 9
    assert s["year_span"][0] < 1950
    assert "Not yet assessed" in s["evidence_tiers"], "events must not read as established"


def test_nexus_graph_and_claims():
    g = client.get("/api/nexus/graph", params={"limit": 20}).json()
    assert g["node_count"] > 0 and g["edge_count"] > 0
    cl = client.get("/api/nexus/claims").json()
    assert cl["count"] >= 9
    for c in cl["claims"]:
        assert c["source_url"].startswith("http")
        assert c["evidence_label"], "a claim must carry an evidence label"


def test_gallery_merges_crawled_derivatives():
    """Crawled QC-passed derivatives must reach the gallery, quarantined ones must not."""
    data = client.get("/api/gallery/events").json()
    assert data["count"] >= 10
    # no gallery entry may point at a quarantined derivative
    for e in data["events"]:
        if not e["photo_count"]:
            continue
        g = client.get(f"/api/gallery/{e['id']}").json()
        for p in g["photos"]:
            if p.get("origin") == "discovery":
                assert p.get("qc_state") in ("pass", "warn"), p


def test_case_records_cover_the_workbook():
    d = client.get("/api/case-records").json()
    assert d["count"] >= 25
    for status in d["status_totals"]:
        assert status in ("Confirmed", "Partly confirmed", "Alleged / disputed")
