"""WNE Cite: citation objects, formats, cite-check, evidence pack, KPI board."""
import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

import app as A

client = TestClient(A.app)


def _db():
    con = sqlite3.connect(str(A.DB))
    con.row_factory = sqlite3.Row
    return con


def _mk_quote():
    aid = uuid.uuid4().hex
    qid = uuid.uuid4().hex
    with _db() as con:
        con.execute("INSERT INTO articles(id,event_id,source_url,title,author,publication,published_at,text,text_hash,rights_status,authenticity_lane) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (aid, "jfk", "https://example.org/doc", "Test document", "Author", "Test Press", "1964-01-01",
                     "Some text.", uuid.uuid4().hex, "public-domain", "archive"))
        con.execute("INSERT INTO quotes(id,article_id,event_id,speaker,text,locator,page_ref,timecode) VALUES(?,?,?,?,?,?,?,?)",
                    (qid, aid, "jfk", "Witness", "I heard shots from the knoll.", "p. 42", "42", ""))
        con.commit()
    return aid, qid


def test_cite_quote_builds_formats_and_locations():
    aid, qid = _mk_quote()
    cid = "wne:va:q:" + qid
    r = client.get("/api/cite/" + cid)
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["schema"] == "wne.citation.v1" and c["kind"] == "quote"
    assert c["event_id"] == "jfk" and c["speaker"] == "Witness"
    assert "knoll" in c["formats"]["chicago"] and c["permalink"].endswith("/cite/" + cid)
    for k in ("chicago", "mla", "apa", "wne", "credit", "permalink"):
        assert c["formats"].get(k)
    assert c["verified"]["status"] in ("unchecked", "verified")
    # article citation also works
    r2 = client.get("/api/cite/wne:va:a:" + aid)
    assert r2.status_code == 200 and r2.json()["kind"] == "article"


def test_cite_formats_endpoint_and_style_param():
    _aid, qid = _mk_quote()
    cid = "wne:va:q:" + qid
    f = client.get("/api/cite/" + cid + "/formats").json()
    assert set(["chicago", "mla", "apa", "wne", "credit", "permalink"]).issubset(f["formats"].keys())
    txt = client.get("/api/cite/" + cid, params={"style": "chicago"}).text
    assert "WNE Visual Archive" in txt and "knoll" in txt


def test_cite_unknown_id_is_404():
    assert client.get("/api/cite/wne:va:q:doesnotexist").status_code == 404
    assert client.get("/api/cite/not-a-cite-id").status_code == 404
    assert client.post("/api/cite/wne:va:q:nope/check").status_code == 404


def test_gallery_photos_have_cite_ids_and_citation_page_renders():
    g = client.get("/api/gallery/jfk").json()
    assert g["photos"], "no jfk photos"
    p = g["photos"][0]
    assert p.get("cite_id", "").startswith("wne:va:")
    c = client.get("/api/cite/" + p["cite_id"]).json()
    assert c["kind"] == "photo" and c["title"]
    assert c["sha256"] and len(c["sha256"]) == 64
    assert c["image_url"]
    page = client.get("/cite/" + p["cite_id"])
    assert page.status_code == 200 and "WNE Cite" in page.text and "Chicago" in page.text
    # local cite-check (no network): local sha present -> verified
    chk = client.post("/api/cite/" + p["cite_id"] + "/check").json()
    assert chk["status"] == "verified"
    again = client.get("/api/cite/" + p["cite_id"]).json()
    assert again["verified"]["status"] == "verified"


def test_evidence_pack_markdown_and_json():
    _aid, _qid = _mk_quote()
    r = client.get("/api/evidence-pack/jfk")
    assert r.status_code == 200
    assert "Evidence Pack" in r.text and "## Photos" in r.text and "cite wne:va:" in r.text
    j = client.get("/api/evidence-pack/jfk", params={"format": "json"}).json()
    assert j["schema"] == "wne.evidence-pack.v1" and j["event"]["id"] == "jfk"
    assert isinstance(j["photos"], list) and j["photos"] and j["photos"][0]["cite_id"].startswith("wne:va:")
    assert client.get("/api/evidence-pack/no-such-event").status_code == 404


def test_kpis_endpoint_shape():
    k = client.get("/api/kpis").json()
    assert k["schema"] == "wne.visual-archive.kpis.v1"
    assert k["events"]["total"] == 67
    e = k["events"]
    assert e["deep"] + e["substantial"] + e["developing"] + e["seed"] + e["empty"] == 67
    assert k["galleries"]["photos"] >= 1 and k["galleries"]["events"] >= 1
    assert isinstance(k["jobs"], dict) and isinstance(k["cite_checks"], dict)
