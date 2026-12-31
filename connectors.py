"""WNE Visual Archive — live source connectors (Phase 4 expansion).

Each connector returns (entries, has_more). Entries use the discovery shape:
    id, provider, title, source_url, preview_url, media_type, creator,
    captured_at, rights, license, notes

Rules kept by every connector:
  * metadata and preview URLs only — nothing here downloads an original file;
  * rights default to `unknown`; a licence string is recorded only when the
    source states one (never inferred);
  * http(s) URLs only in source_url / preview_url.

Commons: the anonymous CirrusSearch endpoint is rate-limited (HTTP 429 /
"search is currently too busy"), so search retries and then falls back to the
event's curated categories (commons_categories.json), which use the
categorymembers generator and are not rate limited.
"""
from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = ("WNE-VisualArchive/2.9 (local research catalogue; "
      "https://github.com/seeblack901-sketch/WNE-VisualArchive)")
ROOT = Path(__file__).resolve().parent
CATEGORIES_FILE = ROOT / "commons_categories.json"

def _clean(text):
    s = str(text or "").replace("\u00a0", " ").replace("&#160;", " ")
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _is_http(url):
    return isinstance(url, str) and url.startswith(("http://", "https://"))


def fetch_json(url, timeout=35, retries=2, backoff=1.5):
    """GET a JSON document with a descriptive User-Agent and bounded retry on 429/5xx."""
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(backoff * (attempt + 1))
                continue
            raise
        except Exception as exc:  # noqa: BLE001 - timeout / connection error
            last = exc
            if attempt < retries:
                time.sleep(backoff * (attempt + 1))
                continue
            raise
    raise last  # pragma: no cover


# ---------------------------------------------------------------------------
# Openverse (Creative Commons aggregate: Flickr, museums, Wikimedia, ...)
# ---------------------------------------------------------------------------

def parse_openverse(data, limit=50):
    out = []
    for it in (data or {}).get("results") or []:
        landing = it.get("foreign_landing_url") or it.get("url") or ""
        preview = it.get("thumbnail") or it.get("url") or ""
        if not (_is_http(landing) and _is_http(preview)):
            continue
        lic = (it.get("license") or "").strip()
        parts = []
        if lic:
            parts.append("CC " + lic + (" " + str(it.get("license_version")) if it.get("license_version") else ""))
        if it.get("source"):
            parts.append("via " + str(it.get("source")))
        out.append({
            "id": "openverse:" + str(it.get("id") or len(out)),
            "provider": "Openverse (Creative Commons)",
            "title": _clean(it.get("title"))[:400] or "Untitled",
            "source_url": landing,
            "preview_url": preview,
            "media_type": "image",
            "creator": _clean(it.get("creator"))[:250],
            "captured_at": str(it.get("created_on") or "")[:40],
            "rights": "unknown",
            "license": " ".join(parts)[:400],
            "notes": "Openverse aggregate lead. Verify the original source and licence at the landing page.",
        })
    return out[:limit]


def search_openverse(q, limit=24, page=1):
    size = min(max(1, int(limit or 1)), 20)
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": q, "page_size": size, "page": max(1, int(page or 1))})
    data = fetch_json(url)
    total = int(data.get("result_count") or 0)
    return parse_openverse(data, size), total > max(1, int(page or 1)) * size


# ---------------------------------------------------------------------------
# Flickr public feed (tag-based, no API key)
# ---------------------------------------------------------------------------

def parse_flickr(data, limit=50):
    out = []
    for it in (data or {}).get("items") or []:
        link = it.get("link") or ""
        preview = (it.get("media") or {}).get("m") or ""
        if not (_is_http(link) and _is_http(preview)):
            continue
        out.append({
            "id": "flickr:" + str(it.get("link")),
            "provider": "Flickr public feed",
            "title": _clean(it.get("title"))[:400] or "Flickr photo",
            "source_url": link,
            "preview_url": preview,
            "media_type": "image",
            "creator": _clean(it.get("author"))[:250],
            "captured_at": str(it.get("date_taken") or "")[:40],
            "rights": "unknown",
            "license": "unknown - check photo page",
            "notes": "Flickr public feed (recent public uploads by tag; small preview). Rights unknown.",
        })
    return out[:limit]


def search_flickr(q, limit=24, page=1):
    if int(page or 1) > 1:
        return [], False
    tags = ",".join(w for w in re.split(r"[^A-Za-z0-9]+", q or "") if len(w) > 1)[:200]
    if not tags:
        return [], False
    url = "https://www.flickr.com/services/feeds/photos_public.gne?" + urllib.parse.urlencode(
        {"tags": tags, "format": "json", "nojsoncallback": 1})
    data = fetch_json(url)
    return parse_flickr(data, limit), False


# ---------------------------------------------------------------------------
# Library of Congress — Prints & Photographs (pictures.search) and /photos/
# ---------------------------------------------------------------------------

_LOC_PLACEHOLDERS = ("pictures/static/images", "notdigitized", "not_digitized")


def _loc_entry(provider, ident, title, source, preview, date="", creator="", rights=""):
    if not _is_http(source):
        return None
    if preview and any(p in preview.lower() for p in _LOC_PLACEHOLDERS):
        preview = ""
    return {
        "id": provider + ":" + str(ident),
        "provider": {"loc": "Library of Congress", "locpictures": "LOC Prints & Photographs"}.get(provider, provider),
        "title": _clean(title)[:400] or "Untitled",
        "source_url": source,
        "preview_url": preview if _is_http(preview) else "",
        "media_type": "image",
        "creator": _clean(creator)[:250],
        "captured_at": str(date or "")[:80],
        "rights": "unknown",
        "license": _clean(rights)[:400] or "unknown - check item page",
        "notes": "Library of Congress catalogue lead. Verify the item page and rights.",
    }


def parse_locpictures(data, limit=50):
    out = []
    for it in (data or {}).get("results") or []:
        img = it.get("image") or {}
        preview = img.get("full") or img.get("thumb") or ""
        if not preview or any(p in preview.lower() for p in _LOC_PLACEHOLDERS):
            continue  # not digitised
        links = it.get("links") or {}
        source = links.get("item") or ""
        creator = it.get("creator") or ""
        if isinstance(creator, list):
            creator = ", ".join(str(x) for x in creator[:3])
        e = _loc_entry("locpictures", it.get("pk") or it.get("index") or len(out),
                       it.get("title"), source, preview,
                       it.get("created_published_date") or it.get("created") or "", creator, "")
        if e:
            out.append(e)
    return out[:limit]


def search_locpictures(q, limit=24, page=1):
    size = min(max(1, int(limit or 1)), 50)
    url = "https://www.loc.gov/pictures/search/?" + urllib.parse.urlencode(
        {"q": q, "fo": "json", "c": size, "sp": max(1, int(page or 1))})
    data = fetch_json(url, timeout=45)
    hits = int(((data.get("search") or {}).get("hits")) or 0)
    return parse_locpictures(data, size), hits > max(1, int(page or 1)) * size


def parse_loc_photos(data, limit=50):
    """Parse the LOC /photos/ endpoint results (image_url is a list of sizes)."""
    out = []
    for it in (data or {}).get("results") or []:
        imgs = it.get("image_url") or []
        thumb = next((x for x in reversed(imgs) if _is_http(x)), "") if isinstance(imgs, list) else ""
        source = it.get("id") or ""
        e = _loc_entry("loc", it.get("id") or len(out), it.get("title"), source, thumb,
                       it.get("date") or "", it.get("contributor") or "", it.get("rights") or "")
        if e:
            out.append(e)
    return out[:limit]


def search_loc(q, limit=24, page=1):
    """LOC /photos/ first (rich image_url lists); fall back to pictures.search."""
    try:
        url = "https://www.loc.gov/photos/?" + urllib.parse.urlencode(
            {"fo": "json", "q": q, "c": min(max(1, int(limit or 1)), 50), "sp": max(1, int(page or 1))})
        data = fetch_json(url, timeout=45)
        entries = parse_loc_photos(data, limit)
        if entries:
            more = int((data.get("pagination") or {}).get("of") or 0) > max(1, int(page or 1)) * int(limit or 1)
            return entries, more
    except Exception:
        pass
    return search_locpictures(q, limit, page)


# ---------------------------------------------------------------------------
# Smithsonian Open Access (key or the rate-limited DEMO_KEY)
# ---------------------------------------------------------------------------

def parse_smithsonian(data, limit=50):
    out = []
    rows = ((data or {}).get("response") or {}).get("rows") or []
    for it in rows:
        content = it.get("content") or {}
        des = content.get("descriptiveNonRepeating") or {}
        media = (des.get("online_media") or {}).get("media") or []
        if not media:
            continue
        first = media[0] if isinstance(media[0], dict) else {}
        preview = first.get("thumbnail") or first.get("content") or ""
        usage = ((first.get("usage") or {}).get("access") if isinstance(first.get("usage"), dict) else "") or ""
        source = des.get("record_link") or ("https://www.si.edu/object/" + urllib.parse.quote(str(it.get("id") or "")))
        if not _is_http(source):
            continue
        out.append({
            "id": "smithsonian:" + str(it.get("id") or len(out)),
            "provider": "Smithsonian Open Access",
            "title": _clean(it.get("title"))[:400] or "Untitled",
            "source_url": source,
            "preview_url": preview if _is_http(preview) else "",
            "media_type": "image",
            "creator": "",
            "captured_at": "",
            "rights": "unknown",
            "license": (_clean(usage) or "unknown - check record")[:400],
            "notes": "Smithsonian Open Access record with online media. Verify usage rights at the record.",
        })
    return out[:limit]


def search_smithsonian(q, limit=24, page=1, api_key=""):
    key = api_key or os.environ.get("SMITHSONIAN_API_KEY") or "DEMO_KEY"
    size = min(max(1, int(limit or 1)), 50)
    url = "https://api.si.edu/openaccess/api/v1.0/search?" + urllib.parse.urlencode(
        {"api_key": key, "q": q, "rows": size, "start": (max(1, int(page or 1)) - 1) * size})
    data = fetch_json(url)
    total = int(((data.get("response") or {}).get("rowCount")) or 0)
    return parse_smithsonian(data, size), total > max(1, int(page or 1)) * size


# ---------------------------------------------------------------------------
# Wikimedia Commons
# ---------------------------------------------------------------------------

def parse_commons_pages(data, limit=100):
    out = []
    pages = ((data or {}).get("query") or {}).get("pages") or []
    if isinstance(pages, dict):
        pages = list(pages.values())
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}

        def mv(key):
            v = meta.get(key) or {}
            return _clean(v.get("value") if isinstance(v, dict) else v)

        title = str(p.get("title") or "")
        if title.startswith("File:"):
            title = title[5:]
        thumb = ii.get("thumburl") or ii.get("url") or ""
        source = ii.get("descriptionurl") or ""
        if not _is_http(source):
            continue
        out.append({
            "id": "commons:" + str(p.get("pageid") or title),
            "provider": "Wikimedia Commons",
            "title": title[:400] or "Untitled",
            "source_url": source,
            "preview_url": thumb if _is_http(thumb) else "",
            "media_type": "image",
            "creator": mv("Artist")[:250],
            "captured_at": mv("DateTimeOriginal")[:80],
            "rights": "unknown",
            "license": mv("LicenseShortName")[:200],
            "notes": "Wikimedia Commons file. Verify licence, author and provenance on the file page.",
        })
    return out[:limit]


def commons_category(category, limit=24, thumb_width=1280):
    """Files in one Commons category via the categorymembers generator (not rate limited)."""
    params = {
        "action": "query", "generator": "categorymembers", "gcmtitle": category, "gcmtype": "file",
        "gcmlimit": min(max(1, int(limit or 1)), 50), "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": int(thumb_width or 1280),
        "format": "json", "formatversion": 2,
    }
    data = fetch_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params), timeout=40)
    if data.get("error"):
        raise RuntimeError("commons error: " + str((data.get("error") or {}).get("code") or "api error"))
    return parse_commons_pages(data, limit), bool(data.get("continue"))


def search_commons(q, limit=24, page=1, event_id=""):
    """Commons file search with retry; on rate limiting falls back to curated event categories."""
    size = min(max(1, int(limit or 1)), 50)
    params = {
        "action": "query", "generator": "search", "gsrsearch": "filetype:bitmap " + (q or ""),
        "gsrnamespace": 6, "gsrlimit": size, "gsroffset": (max(1, int(page or 1)) - 1) * size,
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1280,
        "format": "json", "formatversion": 2,
    }
    try:
        data = fetch_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params),
                          timeout=40, retries=1, backoff=2.0)
        if data.get("error"):
            raise RuntimeError("commons error: " + str((data.get("error") or {}).get("code") or "api error"))
        return parse_commons_pages(data, size), bool(data.get("continue"))
    except Exception:
        if event_id and int(page or 1) == 1:
            last_exc = None
            for c in commons_categories_for(event_id)[:2]:
                try:
                    entries, more = commons_category(c.get("category"), size)
                    if entries:
                        for e in entries:
                            e["notes"] = ("Commons search was rate limited; showing curated category '%s' instead. "
                                          % c.get("category")) + e["notes"]
                            e["fallback"] = True
                        return entries, more or True
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
            if last_exc:
                raise last_exc
        raise


# ---------------------------------------------------------------------------
# Curated Commons categories per event
# ---------------------------------------------------------------------------

def load_commons_categories():
    try:
        data = json.loads(CATEGORIES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def commons_categories_for(event_id):
    data = load_commons_categories()
    items = data.get(event_id) or []
    return [x for x in items if isinstance(x, dict) and x.get("category")]
