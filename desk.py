"""WNE Visual Archive - Image Desk (Phase 3).

Creates derivative treatments from a source image. The source is never
written to: every operation produces a new file, records its recipe, and
verifies the source's SHA-256 is unchanged before and after the operation.

    original (source) --> recipe --> derivative (data/display_variants/<id>.jpg)

Public API (mounted by app.py):
    GET  /api/desk/catalog
    GET  /api/desk/sources
    POST /api/desk/derive
    GET  /api/desk/derivatives
    GET  /api/desk/derivative/{id}
    DELETE /api/desk/derivative/{id}
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

DESK_SCHEMA = """
CREATE TABLE IF NOT EXISTS image_desk (
  id TEXT PRIMARY KEY,
  source_kind TEXT,           -- 'gallery' | 'derivative'
  source_id TEXT,             -- gallery image id / derivative id
  source_path TEXT,           -- relative to archive root
  source_sha256 TEXT,
  treatment TEXT,
  recipe TEXT,                -- JSON {op: value}
  label TEXT,
  category TEXT,              -- 'headshot'|'b-roll'|'contextual'|'evidence'|'composite'
  rights TEXT DEFAULT 'unknown',
  authenticity_lane TEXT DEFAULT 'recreation',
  output_path TEXT,           -- relative under data/display_variants
  output_sha256 TEXT,
  width INTEGER,
  height INTEGER,
  source_unchanged INTEGER DEFAULT 1,
  note TEXT DEFAULT '',
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_desk_source ON image_desk(source_id);
"""

# Slider specification. The UI renders from this list, so adding an op here
# is enough to expose it.
OPS = [
    {"key": "brightness", "label": "Brightness", "min": -100, "max": 100, "step": 1, "default": 0, "group": "adjust"},
    {"key": "contrast", "label": "Contrast", "min": -100, "max": 100, "step": 1, "default": 0, "group": "adjust"},
    {"key": "exposure", "label": "Exposure", "min": -100, "max": 100, "step": 1, "default": 0, "group": "adjust"},
    {"key": "saturation", "label": "Saturation", "min": 0, "max": 200, "step": 1, "default": 100, "group": "adjust"},
    {"key": "temperature", "label": "Temperature", "min": -100, "max": 100, "step": 1, "default": 0, "group": "adjust"},
    {"key": "sharpness", "label": "Sharpness", "min": 0, "max": 200, "step": 1, "default": 0, "group": "detail"},
    {"key": "noise_reduction", "label": "Noise reduction", "min": 0, "max": 100, "step": 1, "default": 0, "group": "detail"},
    {"key": "blur", "label": "Blur", "min": 0, "max": 60, "step": 1, "default": 0, "group": "detail"},
    {"key": "vignette", "label": "Vignette", "min": 0, "max": 100, "step": 1, "default": 0, "group": "photo"},
    {"key": "grain", "label": "Grain", "min": 0, "max": 100, "step": 1, "default": 0, "group": "photo"},
    {"key": "fade", "label": "Fade", "min": 0, "max": 100, "step": 1, "default": 0, "group": "photo"},
    {"key": "sepia", "label": "Sepia", "min": 0, "max": 100, "step": 1, "default": 0, "group": "photo"},
    {"key": "grayscale", "label": "Grayscale", "min": 0, "max": 1, "step": 1, "default": 0, "group": "photo"},
    {"key": "rotate", "label": "Rotate", "min": -180, "max": 180, "step": 1, "default": 0, "group": "geometry"},
    {"key": "resize", "label": "Width (px)", "min": 0, "max": 4000, "step": 10, "default": 0, "group": "geometry"},
]

PRESETS = {
    "clean": {"label": "Clean / untreated derivative", "recipe": {}, "treatment": "clean"},
    "documentary-neutral": {"label": "Documentary neutral", "recipe": {"contrast": 5, "saturation": 94, "sharpness": 15}, "treatment": "documentary-neutral"},
    "archival-grayscale": {"label": "Archival grayscale", "recipe": {"grayscale": 1, "contrast": 8}, "treatment": "archival-grayscale"},
    "high-contrast-evidence": {"label": "High-contrast evidence", "recipe": {"contrast": 34, "sharpness": 35}, "treatment": "high-contrast-evidence"},
    "film-still": {"label": "Film still", "recipe": {"contrast": 14, "saturation": 92, "vignette": 16, "grain": 5}, "treatment": "film-still"},
    "vintage-photograph": {"label": "Vintage photograph", "recipe": {"fade": 22, "sepia": 25, "vignette": 22, "grain": 8}, "treatment": "vintage-photograph"},
    "historical-print": {"label": "Historical print", "recipe": {"sepia": 45, "contrast": 10, "vignette": 28, "grain": 10}, "treatment": "historical-print"},
    "newspaper-archive": {"label": "Newspaper archive", "recipe": {"grayscale": 1, "contrast": 30, "grain": 22, "vignette": 8, "sharpness": 40}, "treatment": "newspaper-archive"},
}

CATEGORIES = ["evidence", "contextual", "headshot", "b-roll", "composite"]
TREATMENT_NOTICE = "Modern derivative treatment - not the original archival image"


def _now():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_schema(db_path):
    con = sqlite3.connect(str(db_path))
    try:
        con.executescript(DESK_SCHEMA)
        con.commit()
    finally:
        con.close()


# ---------------------------------------------------------------------------
# Recipe application
# ---------------------------------------------------------------------------

def _num(recipe, key, default=0):
    try:
        v = float(recipe.get(key, default) or 0)
    except (TypeError, ValueError):
        v = default
    return v


def apply_recipe(im, recipe):
    """Apply a recipe dict to a PIL image and return a new image."""
    r = recipe or {}
    out = im.convert("RGB")

    # geometry first
    rot = _num(r, "rotate")
    if rot:
        out = out.rotate(-rot, expand=True, resample=Image.BICUBIC)
    if r.get("flip") == "h":
        out = ImageOps.mirror(out)
    elif r.get("flip") == "v":
        out = ImageOps.flip(out)
    crop = r.get("crop")
    if isinstance(crop, dict) and crop:
        w, h = out.size
        try:
            x = max(0.0, min(1.0, float(crop.get("x", 0))))
            y = max(0.0, min(1.0, float(crop.get("y", 0))))
            cw = max(0.02, min(1.0, float(crop.get("w", 1))))
            ch = max(0.02, min(1.0, float(crop.get("h", 1))))
            box = (int(x * w), int(y * h), int(min(1.0, x + cw) * w), int(min(1.0, y + ch) * h))
            if box[2] - box[0] > 4 and box[3] - box[1] > 4:
                out = out.crop(box)
        except (TypeError, ValueError):
            pass

    # tone
    if _num(r, "grayscale"):
        out = out.convert("L").convert("RGB")

    exp = _num(r, "exposure")
    if exp:
        out = ImageEnhance.Brightness(out).enhance(max(0.05, 2 ** (exp / 100.0)))
    br = _num(r, "brightness")
    if br:
        out = ImageEnhance.Brightness(out).enhance(max(0.05, 1 + br / 100.0))
    con = _num(r, "contrast")
    if con:
        out = ImageEnhance.Contrast(out).enhance(max(0.05, 1 + con / 100.0))
    sat = _num(r, "saturation", 100)
    if sat != 100:
        out = ImageEnhance.Color(out).enhance(max(0.0, sat / 100.0))

    temp = _num(r, "temperature")
    if temp:
        # warm (+): raise red, lower blue. cool (-): opposite.
        shift = temp / 100.0 * 38.0
        rch, gch, bch = out.split()
        rch = rch.point(lambda p: max(0, min(255, int(p + shift))))
        bch = bch.point(lambda p: max(0, min(255, int(p - shift))))
        out = Image.merge("RGB", (rch, gch, bch))

    sep = _num(r, "sepia")
    if sep:
        alpha = max(0.0, min(1.0, sep / 100.0))
        gray = out.convert("L")
        sepia_layer = ImageOps.colorize(gray, black=(38, 24, 10), white=(255, 240, 208))
        out = Image.blend(out, sepia_layer, alpha)

    fade = _num(r, "fade")
    if fade:
        a = max(0.0, min(0.9, fade / 100.0 * 0.55))
        paper = Image.new("RGB", out.size, (236, 228, 210))
        out = Image.blend(out, paper, a)
        out = ImageEnhance.Contrast(out).enhance(1 - a * 0.35)

    nr = _num(r, "noise_reduction")
    if nr > 0:
        out = out.filter(ImageFilter.MedianFilter(size=3 if nr < 50 else 5))

    sharp = _num(r, "sharpness")
    if sharp:
        out = out.filter(ImageFilter.UnsharpMask(radius=1.6, percent=int(sharp), threshold=2))

    blur = _num(r, "blur")
    if blur > 0:
        out = out.filter(ImageFilter.GaussianBlur(radius=blur))

    vig = _num(r, "vignette")
    if vig > 0:
        mask = Image.radial_gradient("L").resize(out.size)
        k = max(0.0, min(1.0, vig / 100.0))
        # radial_gradient: 0 centre -> 255 corners. blend toward a dark edge.
        dark = ImageEnhance.Brightness(out).enhance(1.0 - 0.5 * k)
        out = Image.composite(out, dark, ImageChops.invert(mask.point(lambda p: int(p * k))))

    grain = _num(r, "grain")
    if grain > 0:
        sigma = max(1.0, grain * 0.9)
        noise = Image.effect_noise(out.size, sigma).convert("L")
        noise_rgb = Image.merge("RGB", (noise, noise, noise))
        alpha = min(0.45, 0.06 + grain / 100.0 * 0.3)
        out = Image.blend(out, ImageChops.overlay(out, noise_rgb), alpha)

    rw = _num(r, "resize")
    if rw and rw > 8 and rw < out.width:
        nh = max(1, round(out.height * rw / out.width))
        out = out.resize((int(rw), nh), Image.LANCZOS)

    return out


def derive(source_path: Path, recipe: dict, out_dir: Path, treatment="custom", label="", max_width=2400):
    """Render one derivative. Returns dict with output info. Source is not modified."""
    out_dir.mkdir(parents=True, exist_ok=True)
    before = sha256_file(source_path)
    with Image.open(source_path) as im0:
        im = ImageOps.exif_transpose(im0).convert("RGB")
        if im.width > max_width:
            im = im.resize((max_width, max(1, round(im.height * max_width / im.width))), Image.LANCZOS)
        result = apply_recipe(im, recipe)
    did = uuid.uuid4().hex[:20]
    outp = out_dir / f"{did}.jpg"
    result.save(outp, "JPEG", quality=90, optimize=True)
    after = sha256_file(source_path)
    return {
        "id": did,
        "output_path": f"{did}.jpg",
        "output_sha256": sha256_file(outp),
        "width": result.width,
        "height": result.height,
        "source_sha256_before": before,
        "source_sha256_after": after,
        "source_unchanged": before == after,
        "treatment": treatment,
        "label": label or TREATMENT_NOTICE,
        "recipe": json.dumps(recipe or {}, ensure_ascii=False),
    }
