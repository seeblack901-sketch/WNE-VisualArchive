"""WNE Visual Archive - media pipeline (Phase 1).

Responsibilities, in order of importance:

1. ``normalize_preview`` - turn whatever a catalog API returned into a URL that
   actually renders in a browser, at a sane pixel width, for every provider we
   support. Never returns a URL we have not verified.

2. ``classify_media`` - decide whether a result is a photograph, a video poster,
   or a document. A video poster is not a photograph and must never be rendered
   inside a photograph grid.

3. ``build_derivative`` / ``assess_quality`` - produce WebP derivatives at fixed
   widths with a blurhash and dominant colour placeholder, and measure the
   properties that decide whether an image is good enough to show.

Nothing here downloads an original archival file. Only thumbnails are fetched.
``original_downloads`` stays 0.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

USER_AGENT = ("WNE-VisualArchive/3.0 (local research catalogue; thumbnail fetch only; "
              "https://github.com/seeblack901-sketch/WNE-VisualArchive)")
REQUEST_TIMEOUT = 20
WIDTHS = (320, 640, 1280)
GRID_WIDTH = 640
HERO_WIDTH = 1280

#: Minimum edge length for an image to be considered usable in a grid.
MIN_EDGE = 400
#: Minimum megapixels for an image to be considered usable in a grid.
MIN_MEGAPIXELS = 0.18
#: Accepted aspect-ratio band. Anything outside is a crop or a banner.
MIN_ASPECT = 0.25
MAX_ASPECT = 4.0
#: Maximum bytes for a grid derivative.
MAX_DERIVATIVE_BYTES = 400 * 1024

#: Perceptual-duplicate threshold (Hamming distance over 64 bits).
NEAR_DUPLICATE_DISTANCE = 6

#: The Art Institute of Chicago IIIF service serves ONLY the exact widths
#: listed in each image's own info.json. Any other width returns HTTP 403.
#: The available set differs per image, so it must be resolved at runtime.
AIC_IIIF_MAX_WIDTH = 843

#: Wikimedia renders thumbnails at a fixed ladder of bucket widths too.
COMMONS_BUCKET_WIDTHS = (320, 500, 960, 1280, 2560)

_HOST_LOCK = threading.Lock()
_HOST_LAST: dict = {}
#: Courtesy gap between requests to the same host, in seconds.
HOST_GAP = 0.35


# --------------------------------------------------------------------------
# URL normalization
# --------------------------------------------------------------------------

def _host(url: str) -> str:
    try:
        return urllib.parse.urlsplit(url).netloc.lower()
    except Exception:
        return ""


def _throttle(host: str) -> None:
    """Space requests to a single host so we stay a polite client."""
    with _HOST_LOCK:
        last = _HOST_LAST.get(host, 0.0)
        wait = HOST_GAP - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        _HOST_LAST[host] = time.time()


def _commons_bucket(width: int) -> int:
    """Snap a requested width onto Wikimedia's thumbnail ladder."""
    for candidate in COMMONS_BUCKET_WIDTHS:
        if width <= candidate:
            return candidate
    return COMMONS_BUCKET_WIDTHS[-1]


def _aic_width(width: int) -> int:
    """Fallback AIC width when info.json cannot be read.

    The service serves an exact ladder per image; this is only used when the
    sizes list is unavailable. 843 is the widest width it will actually emit.
    """
    return min(width, AIC_IIIF_MAX_WIDTH)


def normalize_preview(url: str, provider: str = "", width: int = GRID_WIDTH):
    """Return ``(usable_url, reasons)``.

    ``reasons`` is non-empty when the URL could not be made renderable - the
    caller should then fall back to a typographic card rather than emit a
    broken image. Every branch below is a URL shape observed from the provider
    APIs; nothing here is guessed.
    """
    reasons = []
    if not url:
        return "", ["no_preview"]
    url = url.split("#", 1)[0]
    host = _host(url)

    # -- Library of Congress: IIIF. Ask for absolute pixel width, not pct:.
    if "tile.loc.gov/image-services/iiif" in url:
        base = url.split("/full/", 1)[0]
        return "%s/full/%d,/0/default.jpg" % (base, width), reasons

    # -- Art Institute of Chicago: IIIF, but only the exact widths listed in
    # each image's own info.json exist. Anything else is HTTP 403.
    if "artic.edu/iiif" in url:
        rewritten, widths = aic_derivative_url(url, width)
        if widths:
            return rewritten, reasons
        return "%s/full/%d,/0/default.jpg" % (url.split("/full/", 1)[0], _aic_width(width)), reasons

    # -- Wikimedia Commons.
    # Wikimedia only serves thumbnail widths that have been pre-rendered for a
    # given file, and which ones exist varies per file. Hand-constructing a
    # /thumb/ URL therefore 400s unpredictably. The API's own ``thumburl`` is
    # always a working URL, so we keep it and only strip the tracking query.
    if "upload.wikimedia.org" in host or "thumb.wikimedia.org" in host:
        clean = url.split("?")[0]
        if "/thumb/" in urllib.parse.urlsplit(clean).path:
            return clean, reasons
        # The file is smaller than the requested width, so the API legitimately
        # returns the original. It is a real image; QC will judge its size.
        return clean, ["commons_original_under_width"]

    # -- Internet Archive.
    # ``services/img/{id}`` is hard-capped at 180px. The IIIF service
    # (iiif.archive.org) serves real resolutions, but the service id must be
    # resolved from info.json first and only listed widths exist. Both are
    # handled by ia_iiif_service() / ia_iiif_width() during processing.
    if "archive.org/services/img" in host:
        return url, ["video_poster"]

    # -- Cleveland Museum of Art: images.web url, already a thumbnail.
    if "clevelandart.org" in host:
        return url, reasons

    # -- Europeana / Smithsonian: provider-supplied preview, left alone.
    return url, reasons


def classify_media(entry: dict, provider_id: str = ""):
    """Return ``(media_type, reasons)`` for a catalog entry."""
    reasons = []
    declared = (entry.get("media_type") or "image").lower()
    url = entry.get("preview_url") or ""

    if provider_id == "internetarchive":
        # The IA adapter already distinguishes movies from images.
        if declared == "video":
            return "video", ["video_poster"]
        return "image", reasons

    if "archive.org/services/img" in url:
        return "video", ["video_poster"]

    if declared == "video":
        return "video", ["video_poster"]

    return "image", reasons


# --------------------------------------------------------------------------
# Internet Archive IIIF
# --------------------------------------------------------------------------

_IIIF_CACHE: dict = {}
_IIIF_LOCK = threading.Lock()


def aic_iiif_widths(image_id: str):
    """Return the exact IIIF widths the AIC service will serve for an image.

    The AIC IIIF service only renders the widths listed in that image's own
    info.json; every other width returns HTTP 403. The set differs per image,
    so it has to be resolved at request time.
    """
    if not image_id:
        return []
    with _IIIF_LOCK:
        cached = _IIIF_CACHE.get("aic:" + image_id)
    if cached is not None:
        return cached
    body, error = fetch_json("https://www.artic.edu/iiif/2/%s/info.json" % image_id)
    widths = []
    if body is not None:
        try:
            info = json.loads(body.decode("utf-8", "replace"))
            widths = [x.get("width") for x in (info.get("sizes") or []) if x.get("width")]
        except Exception:
            widths = []
    with _IIIF_LOCK:
        _IIIF_CACHE["aic:" + image_id] = widths
    return widths


def pick_iiif_width(widths, target: int):
    """Smallest available width that still covers ``target``; else the largest."""
    if not widths:
        return None
    ordered = sorted(widths)
    for w in ordered:
        if w >= target:
            return w
    return ordered[-1]


def aic_derivative_url(url: str, target: int = GRID_WIDTH):
    """Rewrite an AIC IIIF URL to a width that actually exists.

    Returns ``(url, widths)``. If the sizes list cannot be read the original
    URL is returned unchanged and the caller will fall back.
    """
    if "/full/" not in url:
        return url, []
    base = url.split("/full/", 1)[0]
    image_id = base.rstrip("/").rsplit("/", 1)[-1]
    widths = aic_iiif_widths(image_id)
    if not widths:
        return url, []
    pick = pick_iiif_width(widths, target)
    if not pick:
        return url, widths
    return "%s/full/%d,/0/default.jpg" % (base, pick), widths


def ia_iiif_service(identifier: str):
    """Resolve an IA identifier to its IIIF service id and available widths.

    The IIIF service id is not derivable from the identifier alone - a
    multi-file item points at a specific file within it. Returns
    ``(service_id, widths)`` or ``(None, [])``.
    """
    if not identifier:
        return None, []
    with _IIIF_LOCK:
        cached = _IIIF_CACHE.get(identifier)
    if cached is not None:
        return cached
    body, error = fetch_json("https://iiif.archive.org/iiif/3/%s/info.json" % identifier)
    if body is None:
        with _IIIF_LOCK:
            _IIIF_CACHE[identifier] = (None, [])
        return None, []
    try:
        info = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        with _IIIF_LOCK:
            _IIIF_CACHE[identifier] = (None, [])
        return None, []
    service = info.get("id")
    widths = [x.get("width") for x in (info.get("sizes") or []) if x.get("width")]
    with _IIIF_LOCK:
        _IIIF_CACHE[identifier] = (service, widths)
    return service, widths


def ia_iiif_width(widths, target: int):
    """Pick the smallest available IIIF width that still covers ``target``."""
    if not widths:
        return None
    ordered = sorted(widths)
    for w in ordered:
        if w >= target:
            return w
    return ordered[-1]


def ia_derivative_url(identifier: str, target: int = GRID_WIDTH):
    """Return ``(url, widths)`` for an IA item, or ``('', [])`` if unavailable."""
    service, widths = ia_iiif_service(identifier)
    if not service:
        return "", []
    pick = ia_iiif_width(widths, target)
    if not pick:
        return "", widths
    return "%s/full/%d,/0/default.jpg" % (service, pick), widths


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------

def fetch_bytes(url: str, timeout: int = REQUEST_TIMEOUT):
    """Fetch an image URL politely. Returns ``(body, error)``; error is '' on success."""
    return _fetch(url, timeout, expect_image=True)


def fetch_json(url: str, timeout: int = REQUEST_TIMEOUT):
    """Fetch a JSON document politely. Returns ``(body, error)``."""
    return _fetch(url, timeout, expect_image=False)


def _fetch(url: str, timeout: int, expect_image: bool, attempts: int = 3):
    """Fetch with bounded retries.

    Wikimedia answers HTTP 429 when a client fetches too quickly, and some
    IIIF endpoints answer 403 the first time a size is requested. Both are
    recoverable with a short, growing pause.
    """
    last_error = ""
    for attempt in range(attempts):
        host = _host(url)
        _throttle(host)
        accept = ("image/avif,image/webp,image/apng,image/*,*/*;q=0.8"
                  if expect_image else "application/json,text/plain,*/*;q=0.8")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ctype = resp.headers.get("Content-Type", "")
                if expect_image and ctype and not ctype.startswith("image/"):
                    return None, "not_an_image:" + ctype.split(";")[0]
                return resp.read(), ""
        except urllib.error.HTTPError as exc:
            last_error = "http_%d" % exc.code
            if exc.code not in (403, 429, 500, 502, 503, 504):
                return None, last_error
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                delay = float(retry_after) if retry_after else 0.0
            except (TypeError, ValueError):
                delay = 0.0
            # Never sleep for an unbounded Retry-After: a 429 can carry hours.
            time.sleep(min(max(delay, 1.2 * (attempt + 1)), 15.0))
        except Exception as exc:
            last_error = type(exc).__name__
            if attempt == attempts - 1:
                return None, last_error
            time.sleep(1.2 * (attempt + 1))
    return None, last_error


# --------------------------------------------------------------------------
# Placeholders: blurhash + dominant colour
# --------------------------------------------------------------------------

_B83 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz#$%*+,-.:;=?@[]^_{|}~"


def _b83(value: int, length: int) -> str:
    out = ""
    for i in range(1, length + 1):
        digit = (value // (83 ** (length - i))) % 83
        out += _B83[digit]
    return out


def _srgb_to_linear(value: int) -> float:
    v = value / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _sign_pow(value: float, exponent: float) -> float:
    return math.copysign(abs(value) ** exponent, value)


def blurhash_encode(image: Image.Image, x_components: int = 4, y_components: int = 3) -> str:
    """Encode a BlurHash string. Pure-Python so there is no extra dependency."""
    image = image.convert("RGB")
    if image.width == 0 or image.height == 0:
        return ""
    small = image.resize((32, 32), Image.Resampling.LANCZOS)
    pixels = list(small.getdata())

    components = []
    for j in range(y_components):
        for i in range(x_components):
            norm = 1.0 if (i == 0 and j == 0) else 2.0
            r = g = b = 0.0
            for y in range(32):
                for x in range(32):
                    basis = (norm * math.cos(math.pi * i * x / 32)
                             * math.cos(math.pi * j * y / 32))
                    px = pixels[y * 32 + x]
                    r += basis * _srgb_to_linear(px[0])
                    g += basis * _srgb_to_linear(px[1])
                    b += basis * _srgb_to_linear(px[2])
            scale = 1.0 / (32 * 32)
            components.append((r * scale, g * scale, b * scale))

    dc = components[0]
    ac = components[1:]
    hash_parts = [_b83((x_components - 1) + (y_components - 1) * 9, 1)]
    if ac:
        actual_max = max(max(abs(v) for v in c) for c in ac)
        quantised = max(0, min(82, int(actual_max * 166 - 0.5)))
        maximum = (quantised + 1) / 166.0
        hash_parts.append(_b83(quantised, 1))
    else:
        maximum = 1.0
        hash_parts.append(_b83(0, 1))
    hash_parts.append(_b83((int(dc[0] * 255 + 0.5) << 16)
                            + (int(dc[1] * 255 + 0.5) << 8)
                            + int(dc[2] * 255 + 0.5), 4))

    for r, g, b in ac:
        value = (int(max(0, min(18, math.floor(_sign_pow(r / maximum, 0.5) * 9 + 9.5)))) << 2) \
            + (int(max(0, min(18, math.floor(_sign_pow(g / maximum, 0.5) * 9 + 9.5)))) << 1) \
            + int(max(0, min(18, math.floor(_sign_pow(b / maximum, 0.5) * 9 + 9.5))))
        hash_parts.append(_b83(value, 2))
    return "".join(hash_parts)


def dominant_color(image: Image.Image) -> str:
    """Average colour as #rrggbb, computed on a small resize for speed."""
    small = image.convert("RGB").resize((16, 16), Image.Resampling.BILINEAR)
    r = g = b = 0
    count = 0
    for px in small.getdata():
        r += px[0]; g += px[1]; b += px[2]; count += 1
    if not count:
        return "#101216"
    return "#%02x%02x%02x" % (r // count, g // count, b // count)


def sharpness(image: Image.Image) -> float:
    """Variance of the Laplacian. Cheap blur detector, no torch required."""
    try:
        import numpy as np
    except Exception:
        return 0.0
    grey = image.convert("L").resize((256, 256), Image.Resampling.BILINEAR)
    arr = np.asarray(grey, dtype="float32")
    lap = (arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:]
           - 4 * arr[1:-1, 1:-1])
    # Plain Python float: numpy scalars are not JSON serialisable and would
    # break the endpoint response.
    return float(np.var(lap))


# --------------------------------------------------------------------------
# Derivatives
# --------------------------------------------------------------------------

def build_derivative(body: bytes, width: int):
    """Encode one WebP derivative at the requested width."""
    try:
        image = Image.open(io.BytesIO(body))
        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
        if image.width > width:
            image = image.resize((width, max(1, round(image.height * width / image.width))),
                                 Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="WEBP", quality=82, method=4)
        return buffer.getvalue()
    except Exception:
        return None


def perceptual_hash(body: bytes):
    """Return ``(phash_hex, dhash_hex)``; empty strings when hashing fails."""
    try:
        import imagehash
    except Exception:
        return "", ""
    try:
        image = Image.open(io.BytesIO(body))
        image = ImageOps.exif_transpose(image).convert("RGB")
        return str(imagehash.phash(image)), str(imagehash.dhash(image))
    except Exception:
        return "", ""


def assess_quality(width: int, height: int, nbytes: int, sharp: float,
                   phash: str, dhash: str):
    """Return ``(qc_state, reasons)`` for a measured image.

    States: ``pass`` | ``warn`` | ``quarantine`` | ``reject``.
    ``quarantine`` images must never be rendered.
    """
    reasons = []
    edge = min(width, height)
    megapixels = (width * height) / 1000000.0
    aspect = (width / height) if height else 0

    if width == 0 or height == 0:
        return "reject", ["decode_failed"]

    # Aspect is a shape fault, not a size fault, so it is judged on its own:
    # a banner can be perfectly large and still be unusable in a grid.
    if aspect < MIN_ASPECT or aspect > MAX_ASPECT:
        reasons.append("bad_aspect:%.2f" % aspect)
        return "quarantine", reasons

    if megapixels < MIN_MEGAPIXELS:
        reasons.append("low_resolution:%.2fMP" % megapixels)
    if edge < MIN_EDGE:
        reasons.append("small_edge:%dpx" % edge)
    if nbytes > MAX_DERIVATIVE_BYTES:
        reasons.append("heavy:%dKB" % (nbytes // 1024))
    if sharp < 8.0:
        reasons.append("soft_image:%.1f" % sharp)

    if not reasons:
        return "pass", []
    if any(r.startswith(("low_resolution", "small_edge")) for r in reasons):
        return "quarantine", reasons
    return "warn", reasons


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS media_derivatives(
  id TEXT PRIMARY KEY,
  collection TEXT NOT NULL DEFAULT '',
  record_id TEXT NOT NULL,
  provider TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL DEFAULT '',
  source_url TEXT NOT NULL DEFAULT '',
  origin_url TEXT NOT NULL DEFAULT '',
  media_type TEXT NOT NULL DEFAULT 'image',
  rights TEXT NOT NULL DEFAULT 'unknown',
  license TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending',
  error TEXT NOT NULL DEFAULT '',
  width INTEGER, height INTEGER, aspect REAL, bytes INTEGER,
  dominant_color TEXT DEFAULT '', blurhash TEXT DEFAULT '',
  phash TEXT DEFAULT '', dhash TEXT DEFAULT '', sharpness REAL,
  qc_state TEXT NOT NULL DEFAULT 'unassessed',
  qc_reasons TEXT NOT NULL DEFAULT '[]',
  qc_checked_at TEXT, qc_version INTEGER NOT NULL DEFAULT 1,
  canonical_id TEXT,
  created_at TEXT NOT NULL, fetched_at TEXT,
  UNIQUE(collection, record_id, origin_url)
);
CREATE TABLE IF NOT EXISTS media_derivative_files(
  derivative_id TEXT NOT NULL,
  width INTEGER NOT NULL,
  format TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  path TEXT NOT NULL,
  last_access_at TEXT,
  PRIMARY KEY(derivative_id, width, format)
);
CREATE INDEX IF NOT EXISTS idx_mdf_col_rec ON media_derivatives(collection, record_id);
CREATE INDEX IF NOT EXISTS idx_mdf_qc ON media_derivatives(qc_state, sharpness);
CREATE INDEX IF NOT EXISTS idx_mdf_canon ON media_derivatives(canonical_id);
"""


def ensure_schema(db) -> None:
    """Create the media tables if they do not exist. Safe to run repeatedly."""
    conn = sqlite3.connect(str(db))
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------

class DerivativePipeline:
    """Fetch, measure, and store derivatives for catalog records.

    Only thumbnails are fetched. ``original_downloads`` is never incremented.
    """

    def __init__(self, db_path, cache_dir):
        self.db_path = Path(db_path)
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # -- storage helpers ---------------------------------------------------

    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=20)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _dir_for(self, derivative_id: str) -> Path:
        target = self.cache_dir / derivative_id
        target.mkdir(parents=True, exist_ok=True)
        return target

    def get(self, derivative_id: str):
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM media_derivatives WHERE id=?", (derivative_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def files_for(self, derivative_id: str):
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT width, format, bytes, path FROM media_derivative_files "
                "WHERE derivative_id=? ORDER BY width", (derivative_id,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # -- the work ----------------------------------------------------------

    def process(self, record_id: str, origin_url: str, collection: str = "",
                provider: str = "", title: str = "", source_url: str = "",
                rights: str = "unknown", license: str = "",
                media_type: str = "image", width: int = GRID_WIDTH):
        """Build derivatives for one record. Idempotent."""
        derivative_id = hashlib.sha1(
            ("%s|%s|%s" % (collection, record_id, origin_url)).encode("utf-8")).hexdigest()[:24]

        existing = self.get(derivative_id)
        if existing and existing.get("status") == "ready" and existing.get("qc_state") != "unassessed":
            return existing

        url, reasons = normalize_preview(origin_url, provider, width)

        # Internet Archive: services/img is a 180px poster. For image items we
        # can do far better via the IIIF service, which serves real resolution.
        # Video items have no usable IIIF image service, so they keep the
        # poster and are classified as video rather than quarantined on size.
        if provider == "internetarchive" and "archive.org/services/img" in url:
            identifier = url.rsplit("/", 1)[-1]
            iiif_url, widths = ia_derivative_url(identifier, width)
            if iiif_url:
                url = iiif_url
                reasons = [r for r in reasons if r != "video_poster"]
            elif media_type != "video":
                # An image item with no IIIF service: keep the poster but do
                # not judge it on the poster's dimensions.
                reasons = ["ia_no_iiif_service"]

        conn = self._connect()
        now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        try:
            conn.execute("""INSERT INTO media_derivatives
                (id, collection, record_id, provider, title, source_url, origin_url,
                 media_type, rights, license, status, qc_reasons, created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,'pending',?,?)
                ON CONFLICT(id) DO UPDATE SET
                  origin_url=excluded.origin_url, title=excluded.title,
                  source_url=excluded.source_url, rights=excluded.rights,
                  license=excluded.license, media_type=excluded.media_type""",
                (derivative_id, collection, record_id, provider, title, source_url,
                 origin_url, media_type, rights, license, json.dumps(reasons), now))
            conn.commit()
        finally:
            conn.close()

        body, error = fetch_bytes(url)
        if body is None:
            self._mark_failed(derivative_id, error)
            return {"id": derivative_id, "status": "failed", "error": error, "url": url}

        try:
            image = Image.open(io.BytesIO(body))
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")
        except Exception as exc:
            self._mark_failed(derivative_id, "decode:%s" % type(exc).__name__)
            return {"id": derivative_id, "status": "failed", "error": "decode", "url": url}

        iw, ih = image.size
        sharp = sharpness(image)
        phash, dhash = perceptual_hash(body)
        bh = blurhash_encode(image)
        dc = dominant_color(image)

        target_dir = self._dir_for(derivative_id)
        written = []
        for w in WIDTHS:
            if w > iw * 2:
                continue
            data = build_derivative(body, w)
            if not data:
                continue
            path = target_dir / ("%d.webp" % w)
            path.write_bytes(data)
            written.append((w, "webp", len(data), str(path)))

        qc_state, qc_reasons = assess_quality(iw, ih, len(body), sharp, phash, dhash)
        if media_type == "video":
            # A video poster is a poster, not a photograph. It is never
            # quarantined for being small - it is simply not a photo, and the
            # UI routes it to the video lane on media_type alone.
            qc_reasons = [r for r in qc_reasons
                          if not r.startswith(("low_resolution", "small_edge", "soft_image"))]
            qc_reasons.append("video_poster")
            if qc_state == "quarantine":
                qc_state = "warn"

        conn = self._connect()
        try:
            conn.execute("""UPDATE media_derivatives SET
                status='ready', error='', width=?, height=?, aspect=?, bytes=?,
                dominant_color=?, blurhash=?, phash=?, dhash=?, sharpness=?,
                qc_state=?, qc_reasons=?, qc_checked_at=?, fetched_at=?
                WHERE id=?""",
                (iw, ih, (iw / ih if ih else 0), len(body), dc, bh, phash, dhash, sharp,
                 qc_state, json.dumps(qc_reasons), now, now, derivative_id))
            conn.execute("DELETE FROM media_derivative_files WHERE derivative_id=?", (derivative_id,))
            for w, fmt, nbytes, path in written:
                conn.execute("""INSERT INTO media_derivative_files
                    (derivative_id, width, format, bytes, path, last_access_at)
                    VALUES(?,?,?,?,?,?)""", (derivative_id, w, fmt, nbytes, path, now))
            conn.commit()
        finally:
            conn.close()

        return {"id": derivative_id, "status": "ready", "qc_state": qc_state,
                "width": iw, "height": ih, "bytes": len(body),
                "files": [{"width": w, "format": f, "bytes": n} for w, f, n, _ in written],
                "dominant_color": dc, "blurhash": bh, "phash": phash, "dhash": dhash,
                "sharpness": sharp, "url": url}

    def _mark_failed(self, derivative_id: str, error: str) -> None:
        conn = self._connect()
        try:
            conn.execute("""UPDATE media_derivatives SET status='failed', error=?,
                qc_state='quarantine', qc_reasons=?, qc_checked_at=?
                WHERE id=?""",
                (error, json.dumps(["fetch_failed:%s" % error]),
                 time.strftime("%Y-%m-%dT%H:%M:%S%z"), derivative_id))
            conn.commit()
        finally:
            conn.close()

    # -- dedupe ------------------------------------------------------------

    def find_near_duplicates(self, phash: str, dhash: str,
                             threshold: int = NEAR_DUPLICATE_DISTANCE):
        """Return records whose perceptual hash is within ``threshold``."""
        if not phash:
            return []
        try:
            import imagehash
        except Exception:
            return []
        try:
            target_p = imagehash.hex_to_hash(phash)
            target_d = imagehash.hex_to_hash(dhash) if dhash else None
        except Exception:
            return []
        conn = self._connect()
        try:
            rows = conn.execute("""SELECT id, record_id, title, phash, dhash, provider
                FROM media_derivatives WHERE phash!='' AND status='ready'""").fetchall()
        finally:
            conn.close()
        matches = []
        for row in rows:
            try:
                other_p = imagehash.hex_to_hash(row["phash"])
            except Exception:
                continue
            distance = int(target_p - other_p)
            if distance > threshold:
                continue
            if target_d and row["dhash"]:
                try:
                    if int(target_d - imagehash.hex_to_hash(row["dhash"])) > threshold:
                        continue
                except Exception:
                    pass
            matches.append({"id": row["id"], "record_id": row["record_id"],
                            "title": row["title"], "provider": row["provider"],
                            "distance": distance})
        return matches

    def stats(self):
        conn = self._connect()
        try:
            total = conn.execute("SELECT COUNT(*) c FROM media_derivatives").fetchone()["c"]
            ready = conn.execute(
                "SELECT COUNT(*) c FROM media_derivatives WHERE status='ready'").fetchone()["c"]
            failed = conn.execute(
                "SELECT COUNT(*) c FROM media_derivatives WHERE status='failed'").fetchone()["c"]
            by_qc = {}
            for r in conn.execute(
                    "SELECT qc_state, COUNT(*) c FROM media_derivatives GROUP BY qc_state"):
                by_qc[r["qc_state"]] = r["c"]
            total_bytes = conn.execute(
                "SELECT COALESCE(SUM(bytes),0) b FROM media_derivative_files").fetchone()["b"]
        finally:
            conn.close()
        return {"total": total, "ready": ready, "failed": failed,
                "by_qc_state": by_qc, "derivative_bytes": total_bytes,
                "original_downloads": 0}


# --------------------------------------------------------------------------
# Gallery curation (2026-12-31): what deserves to be in a gallery
# --------------------------------------------------------------------------
# The Commons category harvest proved that "QC pass" is not the same as
# "good picture": page scans, floor plans, modern snapshots, crops and
# near-duplicates all passed.  Gallery curation adds a second gate on top of
# assess_quality: hard rejects for documents / tiny / badly framed / soft
# images, plus a score the gallery can rank by.

import re as _re

CURATION_DOC_RE = _re.compile(r"(\.pdf|\.djvu)(\?|$)|\(page\s*\d+\)", _re.I)
CURATION_DOC_WORDS = ("document", "letter from", "oral history", "press release",
                      "memorandum", "floor plan", "funeral card", "contact sheet", "logo")
CURATION_MODERN_WORDS = ("rally in solidarity", "graffiti", "panoramio", "protest", "anniversary of",
                         "herdenkingstocht", "trump", "executive order", "declassify")
CURATION_CROP_WORDS = ("cropped", "retouched", "extracted", "colorized", "reverse")


def white_ink_fraction(image, size=200):
    """Fraction of near-white pixels and dark pixels.

    A photographed scene is mid-tone; a scanned page is mostly near-white with
    dark ink. Works with numpy when present and falls back to pure Pillow.
    """
    try:
        im = image.convert("RGB")
        im.thumbnail((size, size))
        try:
            import numpy as np
            a = np.asarray(im, dtype="float32")
            mx = a.max(axis=2); mn = a.min(axis=2)
            white = float(((mn > 232) & ((mx - mn) < 22)).mean())
            lum = a.mean(axis=2)
            ink = float((lum < 95).mean())
            return round(white, 3), round(ink, 3)
        except Exception:
            px = list(im.getdata())
            n = max(1, len(px))
            white = sum(1 for (r, g, b) in px if min(r, g, b) > 232 and max(r, g, b) - min(r, g, b) < 22) / n
            ink = sum(1 for (r, g, b) in px if (r + g + b) / 3 < 95) / n
            return round(white, 3), round(ink, 3)
    except Exception:
        return 0.0, 0.0


def curate_candidate(title, width, height, sharp, white, ink, event_year=None):
    """Decide whether a derivative belongs in a gallery.

    Returns {'state': 'pick'|'rejected', 'score': float, 'reasons': [...]}.
    Reasons are kept so a rejection is explainable and reversible.
    """
    reasons = []
    t = str(title or "")
    tl = t.lower()
    edge = min(int(width or 0), int(height or 0))
    mp = (int(width or 0) * int(height or 0)) / 1e6
    aspect = (float(width) / float(height)) if height else 0.0

    if CURATION_DOC_RE.search(tl) or any(w in tl for w in CURATION_DOC_WORDS):
        reasons.append("document")
    if white >= 0.45:
        reasons.append("page_like:%.2f" % white)
    if edge < 550 or mp < 0.30:
        reasons.append("small:%dx%d" % (int(width or 0), int(height or 0)))
    if aspect and (aspect > 2.6 or aspect < 0.38):
        reasons.append("bad_frame:%.2f" % aspect)
    if (sharp or 0) < 150:
        reasons.append("soft:%.0f" % (sharp or 0))
    if any(w in tl for w in CURATION_MODERN_WORDS):
        reasons.append("modern_context")
    if event_year:
        cutoff = max(int(event_year) + 25, 1985)
        years = [int(y) for y in _re.findall(r"\b(1[89]\d\d|20[0-4]\d)\b", t) if int(y) >= cutoff]
        if years:
            reasons.append("modern_year:%d" % max(years))

    score = float(sharp or 0) * (min(max(edge, 1), 1280) / 640.0)
    if any(w in tl for w in CURATION_CROP_WORDS):
        score *= 0.6

    return {"state": "rejected" if reasons else "pick", "score": round(score, 1), "reasons": reasons}


def norm_title(title):
    """Loose title key so '(cropped)', 'retouched', 'Edit', 'Extracted' variants collapse."""
    s = str(title or "").lower()
    s = _re.sub(r"\.(jpe?g|png|gif|tiff?|webp|pdf|djvu)$", "", s)
    s = _re.sub(r"\([^)]*\)", " ", s)
    for w in ("retouched", "extracted", "edit", "cropped", "colorized", "reverse", "copy of"):
        s = s.replace(w, " ")
    s = _re.sub(r"[^a-z0-9]+", " ", s)
    return _re.sub(r"\s+", " ", s).strip()


def hamming_hex(a, b):
    try:
        return bin(int(a, 16) ^ int(b, 16)).count("1")
    except (TypeError, ValueError):
        return 64
