"""Unit tests for processing helpers: contact sheets, subtitles, OCR."""
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

import processing


def _make_img(path, color=(200, 40, 40), size=(120, 80), text=None):
    im = Image.new("RGB", size, color)
    if text:
        d = ImageDraw.Draw(im)
        d.text((10, 20), text, fill=(255, 255, 255))
    im.save(path, "JPEG")
    return path


def test_parse_srt_with_millisecond_timestamps():
    srt = ("1\n00:00:00,000 --> 00:00:05,000\nDealey Plaza, Dallas.\n\n"
           "2\n00:00:05,500 --> 00:00:10,250\nThe Texas School Book Depository.\n")
    cues = processing.parse_subtitles(srt)
    assert len(cues) == 2
    assert cues[0]["start_s"] == 0.0 and cues[0]["end_s"] == 5.0
    assert cues[1]["start_s"] == 5.5 and cues[1]["end_s"] == 10.25
    assert "Dealey Plaza" in cues[0]["text"]


def test_parse_vtt_short_timestamps_and_voice_tag():
    vtt = "WEBVTT\n\n00:01.000 --> 00:04.500\n<v Witness>I heard shots.\n"
    cues = processing.parse_subtitles(vtt)
    assert len(cues) == 1
    assert cues[0]["start_s"] == 1.0 and cues[0]["end_s"] == 4.5
    assert cues[0]["speaker"] == "Witness"
    assert cues[0]["text"] == "I heard shots."


def test_contact_sheet_renders_all_images(tmp_path):
    files = [_make_img(tmp_path / f"a{i}.jpg", color=(40 * i, 80, 120)) for i in range(1, 4)]
    out = tmp_path / "sheet.jpg"
    res = processing.build_contact_sheet(
        [{"file": f, "caption": f"Photo {i} \u2014 test"} for i, f in enumerate(files)],
        out, title="Test Sheet", subtitle="sub", columns=2, cell=200)
    assert out.is_file() and out.stat().st_size > 1000
    assert res["count"] == 3
    with Image.open(out) as im:
        assert im.size == (res["width"], res["height"])


def test_contact_sheet_needs_images(tmp_path):
    with pytest.raises(ValueError):
        processing.build_contact_sheet([], tmp_path / "empty.jpg")


@pytest.mark.skipif(not processing.tesseract_available(), reason="tesseract not installed")
def test_ocr_reads_rendered_text(tmp_path):
    from PIL import ImageFont
    im = Image.new("RGB", (640, 160), (255, 255, 255))
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.load_default(size=48)
    except Exception:
        font = ImageFont.load_default()
    d.text((20, 40), "DEALEY PLAZA 1963", fill=(0, 0, 0), font=font)
    p = tmp_path / "text.png"
    im.save(p)
    res = processing.ocr_image(p)
    assert res["ok"] is True
    assert "DEALEY" in res["text"].upper()
