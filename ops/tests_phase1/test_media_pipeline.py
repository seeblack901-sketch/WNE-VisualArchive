"""Phase 1 regression guards: derivatives, gallery keyset, QC gate, normalization.

These lock in the behaviour that Phase 1 introduced. If any of these fail, the
media pipeline has regressed.
"""
import json
import re
import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import media_pipeline as mediapipe  # noqa: E402


# ---------------------------------------------------------------- normalization

def test_normalize_loc_uses_absolute_pixel_width():
    url, reasons = mediapipe.normalize_preview(
        "https://tile.loc.gov/image-services/iiif/service:pnp:highsm:27800:27857/"
        "full/pct:25/0/default.jpg#h=1228&w=1840", "loc", 640)
    assert url.endswith("/full/640,/0/default.jpg")
    # The #h=&w= fragment is not part of the request and must be stripped.
    assert "#" not in url
    assert reasons == []


def test_normalize_commons_keeps_api_thumburl():
    """Wikimedia only serves pre-rendered widths per file, so the API's own
    thumburl must be preserved rather than hand-constructed."""
    api_url = ("https://upload.wikimedia.org/wikipedia/commons/thumb/5/5e/"
               "JFK_Wooden_Fence.jpg/960px-JFK_Wooden_Fence.jpg")
    url, reasons = mediapipe.normalize_preview(api_url, "commons", 640)
    assert url == api_url
    assert reasons == []


def test_normalize_commons_strips_tracking_params():
    url, _ = mediapipe.normalize_preview(
        "https://thumb.wikimedia.org/wikipedia/commons/thumb/5/5e/F.jpg/960px-F.jpg"
        "?utm_source=commons.wikimedia.org&utm_campaign=imageinfo", "commons", 640)
    assert "?" not in url


def test_normalize_empty_url_is_flagged():
    url, reasons = mediapipe.normalize_preview("", "loc", 640)
    assert url == ""
    assert "no_preview" in reasons


def test_normalize_ia_poster_url_is_preserved():
    """The IA poster URL itself is kept; the video flag comes from
    classify_media, which knows the item type."""
    url, reasons = mediapipe.normalize_preview(
        "https://archive.org/services/img/zapruder-film-all-frames", "internetarchive", 640)
    assert url == "https://archive.org/services/img/zapruder-film-all-frames"


def test_classify_media_flags_declared_video():
    media_type, reasons = mediapipe.classify_media(
        {"preview_url": "https://example.org/x.jpg", "media_type": "video"}, "loc")
    assert media_type == "video"
    assert "video_poster" in reasons


# ------------------------------------------------------------------- classify

def test_ia_video_poster_classified_as_video():
    media_type, reasons = mediapipe.classify_media(
        {"preview_url": "https://archive.org/services/img/x", "media_type": "video"},
        "internetarchive")
    assert media_type == "video"
    assert "video_poster" in reasons


def test_ia_image_classified_as_image():
    media_type, _ = mediapipe.classify_media(
        {"preview_url": "https://archive.org/services/img/x", "media_type": "image"},
        "internetarchive")
    assert media_type == "image"


# ----------------------------------------------------------------------- QC

def test_assess_quality_rejects_undecodable():
    state, reasons = mediapipe.assess_quality(0, 0, 0, 0.0, "", "")
    assert state == "reject"
    assert "decode_failed" in reasons


def test_assess_quality_quarantines_small_images():
    state, reasons = mediapipe.assess_quality(320, 240, 9000, 4.0, "a", "b")
    assert state == "quarantine"
    assert any(r.startswith("small_edge") for r in reasons)


def test_assess_quality_passes_good_image():
    state, reasons = mediapipe.assess_quality(2000, 1500, 300000, 120.0, "a", "b")
    assert state == "pass"
    assert reasons == []


def test_assess_quality_warns_on_heavy_file():
    state, reasons = mediapipe.assess_quality(
        2000, 1500, mediapipe.MAX_DERIVATIVE_BYTES + 1000, 120.0, "a", "b")
    assert state == "warn"
    assert any(r.startswith("heavy") for r in reasons)


def test_assess_quality_quarantines_extreme_aspect():
    """A 20:1 banner is unusable in a grid even though it is large."""
    state, reasons = mediapipe.assess_quality(4000, 200, 200000, 90.0, "a", "b")
    assert state == "quarantine"
    assert any(r.startswith("bad_aspect") for r in reasons)


def test_assess_quality_accepts_mild_aspect_variation():
    """A 1.6:1 photo is normal and must not be penalised."""
    state, reasons = mediapipe.assess_quality(1600, 1000, 200000, 90.0, "a", "b")
    assert state == "pass"
    assert reasons == []


# ------------------------------------------------------------------ blurhash

def test_blurhash_is_stable_and_short():
    from PIL import Image
    image = Image.new("RGB", (64, 64), (200, 40, 30))
    first = mediapipe.blurhash_encode(image)
    second = mediapipe.blurhash_encode(image)
    assert first == second
    assert 6 <= len(first) <= 40
    assert first.startswith("L")


def test_dominant_color_of_flat_image():
    from PIL import Image
    assert mediapipe.dominant_color(Image.new("RGB", (32, 32), (200, 40, 30))) == "#c8281e"


# ---------------------------------------------------------------- derivatives

def test_build_derivative_produces_webp():
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (1200, 800), (10, 90, 160)).save(buffer, format="PNG")
    data = mediapipe.build_derivative(buffer.getvalue(), 320)
    assert data is not None
    assert data[:4] == b"RIFF"  # WebP container
    out = Image.open(io.BytesIO(data))
    assert out.width == 320
    # Height follows the source aspect ratio, rounded to the nearest pixel.
    assert abs(out.height - 213) <= 1


def test_build_derivative_of_garbage_returns_none():
    assert mediapipe.build_derivative(b"not an image", 320) is None


# ------------------------------------------------------------------- schema

def test_media_schema_creates_tables(tmp_path):
    db = tmp_path / "t.sqlite3"
    mediapipe.ensure_schema(db)
    conn = sqlite3.connect(str(db))
    try:
        names = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()
    assert "media_derivatives" in names
    assert "media_derivative_files" in names


def test_pipeline_stats_on_empty_db(tmp_path):
    db = tmp_path / "t.sqlite3"
    mediapipe.ensure_schema(db)
    pipeline = mediapipe.DerivativePipeline(db, tmp_path / "cache")
    stats = pipeline.stats()
    assert stats["total"] == 0
    assert stats["original_downloads"] == 0


# ------------------------------------------------------------------- endpoints

@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app import app
    return TestClient(app)


def test_gallery_endpoint_responds(client):
    r = client.get("/api/gallery?limit=5")
    assert r.status_code == 200
    d = r.json()
    assert "items" in d and "next_cursor" in d and "has_more" in d
    assert d["original_downloads"] == 0


def test_gallery_excludes_quarantined(client):
    r = client.get("/api/gallery?limit=200")
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["qc_state"] != "quarantine"


def test_gallery_rejects_bad_cursor(client):
    r = client.get("/api/gallery?cursor=not-valid-base64")
    assert r.status_code == 400


def test_gallery_pagination_has_no_overlap(client):
    first = client.get("/api/gallery?limit=5").json()
    if not first["has_more"]:
        pytest.skip("not enough rows")
    second = client.get("/api/gallery?limit=5&cursor=" + first["next_cursor"]).json()
    ids_a = {i["id"] for i in first["items"]}
    ids_b = {i["id"] for i in second["items"]}
    assert not (ids_a & ids_b)


def test_qc_summary_endpoint(client):
    r = client.get("/api/qc/summary")
    assert r.status_code == 200
    d = r.json()
    assert "stats" in d and "rules" in d
    assert d["original_downloads"] == 0
    assert d["rules"]["near_duplicate_distance"] == mediapipe.NEAR_DUPLICATE_DISTANCE


def test_qc_duplicates_endpoint(client):
    r = client.get("/api/qc/duplicates")
    assert r.status_code == 200
    d = r.json()
    assert "groups" in d
    assert d["original_downloads"] == 0


def test_media_derivatives_endpoint(client):
    r = client.get("/api/media/derivatives?limit=5")
    assert r.status_code == 200
    d = r.json()
    assert "items" in d and "stats" in d
    for item in d["items"]:
        assert "files" in item


def test_gallery_sql_contains_no_offset():
    """Keyset pagination only.

    The gallery SQL must not use OFFSET. This inspects executable lines only:
    docstrings and comments are stripped first, because the prose is allowed
    to name OFFSET in order to say it is not used.
    """
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    marker = "def gallery("
    assert marker in source
    start = source.index(marker)
    end = source.index("@app.get(", start + 10)
    block = source[start:end]

    # Strip the docstring.
    block = re.sub(r'"""(?:.|\n)*?"""', "", block, count=1)
    # Strip comments.
    lines = []
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        lines.append(line)
    code = "\n".join(lines)

    assert "OFFSET" not in code.upper(), "gallery SQL must not use OFFSET"
    # The cursor predicate is what makes it keyset: a comparison against the
    # composite sort key, not a row offset.
    assert "SORT_KEY" in code
    assert "LIMIT ?" in code.upper()


def test_gallery_orders_by_quality_not_insertion():
    """The operator's complaint was 'lowest quality images first'.

    The gallery must rank photographs before video posters and sharp images
    before soft ones, not by insertion order.
    """
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    start = source.index("def gallery(")
    end = source.index("@app.get(", start + 10)
    block = source[start:end]
    assert "ORDER BY \"+SORT_KEY" in block
    # Photographs lead; posters are excluded from the default gallery.
    assert "media_type!='video'" in block


def test_gallery_default_excludes_video_posters(client):
    """Video posters are 180x134 thumbnails. They must not lead the grid."""
    r = client.get("/api/gallery?limit=100")
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["media_type"] != "video"


def test_gallery_video_lane_is_reachable(client):
    """The posters still exist, in their own lane."""
    r = client.get("/api/gallery?limit=50&media_type=video")
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["media_type"] == "video"


def test_gallery_quality_order_is_descending(client):
    """Sharp and large images come first."""
    r = client.get("/api/gallery?limit=30")
    assert r.status_code == 200
    widths = [i["width"] or 0 for i in r.json()["items"]]
    assert widths == sorted(widths, reverse=True)
