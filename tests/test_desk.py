"""Image Desk guarantees: originals are never modified, recipes are stored,
derivatives are labelled, and only source image paths are accepted."""
import hashlib
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

import app as app_module
from app import app

client = TestClient(app)


def _first_source():
    r = client.get("/api/desk/sources", params={"limit": 3})
    assert r.status_code == 200
    src = r.json()["sources"]
    assert src, "no Image Desk sources available"
    return src[0]


def test_desk_catalog_lists_ops_and_presets():
    r = client.get("/api/desk/catalog")
    assert r.status_code == 200
    d = r.json()
    keys = {o["key"] for o in d["ops"]}
    for k in ("brightness", "contrast", "sepia", "grain", "vignette", "rotate", "resize"):
        assert k in keys
    assert "newspaper-archive" in d["presets"]
    assert "modern derivative" in d["notice"].lower()


def test_desk_derive_never_modifies_the_source():
    src = _first_source()
    p = Path(app_module.ROOT) / src["source"]
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    r = client.post("/api/desk/derive", json={
        "source": src["source"],
        "recipe": {"contrast": 18, "sepia": 30, "vignette": 20, "grain": 5, "resize": 640},
        "label": "test derivative", "category": "b-roll", "treatment": "vintage-photograph"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["source_unchanged"] is True
    assert d["width"] == 640
    after = hashlib.sha256(p.read_bytes()).hexdigest()
    assert before == after, "source image was modified"
    # the derivative must be a new file, not the source
    assert d["url"].startswith("/desk/")
    f = client.get(d["url"])
    assert f.status_code == 200 and len(f.content) > 1000
    # record exists and is labelled as a treatment
    got = client.get(f"/api/desk/derivative/{d['id']}").json()
    assert got["recipe"]["sepia"] == 30
    assert got["authenticity_lane"] == "recreation"
    assert got["label"]
    # delete only removes the derivative
    assert client.delete(f"/api/desk/derivative/{d['id']}").status_code == 200
    assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == before


def test_desk_rejects_paths_outside_allowed_roots():
    for bad in ("app.py", "../../app.py", "static/index.html", "/etc/passwd"):
        r = client.post("/api/desk/derive", json={"source": bad, "recipe": {}})
        assert r.status_code in (400, 404), (bad, r.status_code)


def test_desk_records_have_valid_recipe_json():
    src = _first_source()
    r = client.post("/api/desk/derive", json={"source": src["source"], "recipe": {"brightness": 12},
                                            "treatment": "custom"})
    d = r.json()
    lst = client.get("/api/desk/derivatives", params={"source": src["source"]}).json()
    assert lst["count"] >= 1
    item = next(x for x in lst["derivatives"] if x["id"] == d["id"])
    assert isinstance(item["recipe"], dict) and item["recipe"]["brightness"] == 12
    client.delete(f"/api/desk/derivative/{d['id']}")
