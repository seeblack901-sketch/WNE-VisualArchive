"""Video pipeline tests. Skipped when ffmpeg/ffprobe are not installed."""
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

import video as videomod
from app import app

client = TestClient(app)

pytestmark = pytest.mark.skipif(not videomod.ffmpeg_available(), reason="ffmpeg/ffprobe not installed")


def _make_clip(path):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=10",
           "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
           str(path)]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    return r.returncode == 0 and path.is_file()


def test_video_ingest_keyframes_transcript_search(tmp_path, monkeypatch):
    clip = tmp_path / "pytest_clip.mp4"
    if not _make_clip(clip):
        pytest.skip("could not generate a test clip with this ffmpeg build")
    monkeypatch.setenv("WNE_VIDEO_ROOTS", str(tmp_path))

    src = client.get("/api/video/sources").json()
    assert any(s["name"] == "pytest_clip.mp4" for s in src["sources"])

    r = client.post("/api/video/ingest", json={"path": str(clip), "event_id": "jfk",
                                                "title": "pytest clip", "rights": "unknown"})
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    vid = res["video_id"]
    assert abs(res["duration_s"] - 4.0) < 0.6
    assert res["width"] == 320 and res["height"] == 240
    assert res["sha256"] and len(res["sha256"]) == 64

    k = client.post(f"/api/video/{vid}/keyframes", params={"run_now": 1, "interval": 2.0, "scene_threshold": 0.0})
    assert k.status_code == 200, k.text
    assert k.json()["result"]["count"] >= 1

    det = client.get(f"/api/video/{vid}").json()
    assert det["status"] == "keyframes_ready"
    assert len(det["keyframes"]) >= 1
    kf = det["keyframes"][0]["url"]
    f = client.get(kf)
    assert f.status_code == 200 and len(f.content) > 500

    srt = "1\n00:00:00,500 --> 00:00:03,000\nDealey Plaza motorcade pytest phrase.\n"
    t = client.post(f"/api/video/{vid}/transcript", json={"srt": srt, "source": "pytest"})
    assert t.status_code == 200 and t.json()["segments"] == 1

    q = client.get("/api/video/search", params={"q": "motorcade"}).json()
    hit = next((x for x in q["results"] if x["video_id"] == vid), None)
    assert hit is not None
    assert hit["timestamp"] == "00:00.50"
    assert hit["start_s"] == 0.5

    # re-posting a transcript replaces it (no duplicate rows)
    t2 = client.post(f"/api/video/{vid}/transcript", json={"text": "replacement text", "source": "pytest"})
    assert t2.status_code == 200
    det2 = client.get(f"/api/video/{vid}").json()
    assert len(det2["transcript"]) == 1 and det2["transcript"][0]["text"] == "replacement text"


def test_video_sources_rejects_paths_outside_roots():
    r = client.post("/api/video/ingest", json={"path": "/etc/passwd", "event_id": "jfk"})
    assert r.status_code == 400
    r = client.post("/api/video/ingest", json={"path": "../../app.py", "event_id": "jfk"})
    assert r.status_code == 400


def test_video_transcript_requires_text():
    # unknown video -> 404
    r = client.post("/api/video/doesnotexist/transcript", json={"text": "x"})
    assert r.status_code == 404
