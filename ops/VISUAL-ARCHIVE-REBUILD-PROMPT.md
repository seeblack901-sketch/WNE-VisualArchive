# WNE Visual Archive — Rebuild Prompt (v3.0)

> **What this file is.** A single, copy-paste-ready prompt that takes the WNE Visual Archive from
> its current state (a scaffold with concept art where photographs should be) to a museum-grade,
> fast, evidence-honest visual archive. It is written to be handed to a coding agent that has
> filesystem access to the app, or pasted into a new chat with the repo attached.
>
> **Do not paraphrase the prompt.** The sections are ordered deliberately: Diagnosis → Non-negotiables
> → Workstreams → Acceptance tests. The acceptance tests are what make the output verifiable.

---

## PART 1 — THE PROMPT (copy everything below this line into your agent)

---

### ROLE

You are the lead engineer and art director for **WNE Visual Archive**, a local-first FastAPI +
SQLite + vanilla-JS service that presents photographic and documentary evidence for investigative
research (67 events, currently JFK as the deep vertical slice). You are simultaneously responsible
for three things that usually get separated, and you will not be successful if you optimize any
one of them alone:

1. **Integrity** — an image is either archival evidence, an explicitly-labelled recreation, or it is
   not shown. This is non-negotiable and outranks visual polish, speed, and feature count.
2. **Speed** — the operator will keep scrolling. A 400 ms interaction reads as broken.
3. **Beauty** — the operator asked for a museum, not a CMS. Typography, density, and motion are
   part of the product, not decoration.

You have read access to the running service and will verify every claim against it before
changing code. You do not describe work as done unless you have measured it.

---

### CONTEXT — WHAT ACTUALLY EXISTS

**Source of truth (read these before writing a line):**

- Backend: `M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7\app.py` (155 KB, FastAPI, single file)
- Frontend: `…\static\index.html` (98 KB, 428 lines, one inline `<script>` + one inline `<style>`)
- Schema: `…\schema_text_layer.sql`
- Data: `…\data\archive.sqlite3` (67 events, 4 assets, 7 candidates, 46 articles, 53 quotes, 2 claims)
- Tests: `…\tests\` — 62 passing. **Do not break them.**
- Ops patch scripts: `C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\patch_*.py`
  (these regex-patch `index.html` by content — **if you restructure the HTML, these break**)
- Deploy: `deploy_va.py` copies `va_app_working.py` → `app.py` and `va_index_working.html` →
  `static\index.html`. Restart: `restart_va.ps1` (kills port 18904, relaunches uvicorn).
- Service: `http://127.0.0.1:18904/` · health `/health` · status `/api/system/status`

**Measured baseline (2026-11-04, do not trust the numbers in the README — these are current):**

| Probe | Time | Size | Note |
|---|---|---|---|
| `GET /` | 36 ms | 97,711 B | inline script, `Cache-Control: no-store` |
| `GET /api/atlas` | 48 ms | 70,880 B | ~44 % duplicate payload |
| `GET /api/discover?q=…&provider=smart` | **1,422 ms cold** / 12 ms warm | 21,580 B | network-bound |
| `GET /api/assets?limit=5` | 3 ms | **`[]`** | zero assets — every gallery is empty |
| `GET /api/stats` | 3 ms | 58 B | `{events:67, assets:4, video:0, images:0, sources:19}` |
| `GET /api/text/stats` | 23 ms | 50 B | `{articles:46, quotes:53, claims:2}` |
| `static/featured/*.png` × 11 | — | **10,219,254 B** | 1024×768 PNG, ~1 MB each |

---

### DIAGNOSIS — THE SEVEN ROOT CAUSES

Each of these was verified against the running service. Fix the cause, not the symptom.

**1. The cream theme is undocumented drift, not a design decision.**
`patch_css.py` (2026-11-03 19:38) rewrote the entire `<style>` block with the original dark
console palette — `--bg:#08111e; --surface:#112038; --accent:#e8a87c`. **Eight hours later**
`patch_theme.py` (2026-11-04 03:58) injected a `[data-theme="light"]` block at `index.html:17-42`
with `--bg:#f5efe3; --surface:#fffdf6; --border:#d8c9ac; --accent:#a34d16` and flipped the default
via the pre-paint script at `index.html:1`. `README.md:60` still documents *"Responsive **dark**
gallery"*. `ROADMAP.md` and `RELEASE-NOTES-v2.8/v2.9` contain **zero** mentions of theme, cream,
paper, or palette. There is no git history. The theme was never specified by the operator.
Additionally `index.html:394` hardcodes `.atlas-chip.selected{background:#d7c897!important}` —
sand-tan — over a cream page, and keeps navy borders on cream surfaces.

**2. Every "photo" in the product is AI concept art.**
`/api/featured` returns 12 boards, 10 with an image, all `cover_type:"illustrative_concept_art"`,
`evidence_asset:false`, pointing at `/static/featured/va_*_00001_.png`. `index.html:379-390` hardcodes
a *second* copy of that mapping in JS (`atlasArt`). Two events (`numec`, `iran-contra`) have **no
image at all** and render an empty dark cover with no warning. `static/featured/va_feature_00001_.png`
(855 KB) is dead. The app's own dHash flags `va_amdocs` ↔ `va_media_influence` at distance **7**
against its own review threshold of **6** (`app.py:2225`) — they are one template, re-tinted. The
flagship JFK cover scores **15.7/100** on the app's own `/api/qc/assess`.

**3. The gallery is permanently empty.**
`/api/assets` returns `[]`. The only 4 DB rows are `source_name='Test only'`, filtered out at
`app.py:498`. `/api/integrity/duplicates` reports `inspected:0` because it hashes only rows in
`assets`. `/api/thumbnail-cache` reports `cached_thumbnails:0`. **There is no local evidence in the
product.** Every gallery is an empty state; concept art fills the Atlas.

**4. "Endless scroll" does not exist.**
`index.html:239`: `function initDiscoveryScroll(){/* Manual pagination avoids costly automatic
archive queries */}` — an empty stub. There is a "Load more" button at `index.html:246`. No
`IntersectionObserver` anywhere in the file. The operator was told in turn 19 of the source
conversation *"it keeps auto loading nearly infinite other pictures"* and was then explicitly
contradicted in the v2.7 release notes with *"rather than automatically triggering requests while
scrolling."*

**5. Images render at native resolution into thumbnail slots.**
`index.html:245` puts the remote `preview_url` straight into `<img>`. LOC IIIF
`full/pct:25/0/default.jpg` is **380 KB / 1840 px wide**; `pct:100` is **4.3 MB**. A Commons
`thumbnail_unscaled` URL is the full original. These land in a 320 px `.preview` or 230 px `.thumb`.
No `srcset`, no `sizes`, no `width`/`height` (guaranteed CLS), no dominant-color placeholder, no
blurhash. `thumbnail_cache` has 0 rows.

**6. The same photograph appears 2–3 times because dedupe only works inside one provider.**
`/api/discover` returns one row per provider hit. A LOC item and its Commons mirror arrive as two
rows with different `id`s. Verified in one query: `loc:2014632610` ↔ `commons:51199594` ↔
`commons:126517982` (same photo, three rows); `loc:2014632594` ↔ `commons:51793409` ↔
`commons:126508522`; and 12 such pairs in total. Separately the hero at `index.html:245` is
`discoveryResults.find(x=>x.preview_url)` — **literally card #0** — so the first image is on screen
twice. `excluded_low_relevance` reports **0**, and the Art Institute adapter returns Magritte and
Kandinsky paintings for a query about Dealey Plaza, ranked above the real photographs.

**7. The text layer and Article Finder have no UI.**
`/api/text/search` returns 46 articles + 53 quotes + 2 claims and ranks correctly with FTS5.
`/api/phrase-timeline` returns year buckets. **`index.html` contains zero references to
`/text/search`, `/text/stats`, or `/phrase-timeline`** — verified by grep, 0 hits each. The
Article Finder service (`SyncRepo/services/article-finder`, `mission_api.py`, port 18889) is **not
running**; port 18889 has no listener. The operator asked for the Article Finder to feed this app
and to be "beautifully presented" (source conversation turns 15, 16). None of it is surfaced.

---

### NON-NEGOTIABLES

These override any aesthetic instruction, any library choice, and any speed target.

1. **Never present concept art, recreation, or AI generation as archival evidence.** If an image
   cannot be traced to a source record, it is either labelled in the UI or it is not shown. The
   existing `ILLUSTRATIVE ART — NOT EVIDENCE` badge stays until concept art is removed entirely.
2. **`original_downloads` stays `0` in every API response** unless the operator has explicitly
   approved a batch. Derivatives fetched for display are counted separately as
   `derivative_fetches` and are never reported as originals.
3. **Originals are never modified.** Derivative generation writes to a separate cache tree. There
   is a `qc_agent.create_display_variant()` helper — never let it touch source files.
4. **Rights are a first-class field, not a note.** Every rendered item carries rights + source
   attribution + a link to the source record. Where rights are unknown, say so plainly.
5. **Recreations live in an isolated lane** (operator's instruction, source conversation turn 29),
   labelled, and never mixed into an evidence grid.
6. **Deduplication may not silently hide anything.** Near-duplicates are grouped with a visible
   "N near-duplicates" affordance and a toggle to reveal them, not deleted.
7. **The empty state is the truth.** If a collection has no verified imagery, say
   *"0 verified assets · 14 catalog leads awaiting review"* — not a concept-art cover.
8. **No dark-pattern integrity.** A lead is a lead, an asset is an asset, an original is an
   original. The UI vocabulary must not blur them.

---

### WORKSTREAMS

Execute in this order. Each workstream ends with a passing test and a measured number.

#### W1 — Restore the intended visual language, then exceed it

The original palette (`patch_css.py`) was a **dark navy console** (`--bg:#08111e`) — correct in
direction, wrong in execution for a photo museum. Replace both themes with one token system:

- **Ground:** true near-black `#0B0D0F`, gallery felt `#16191D`. **Never beige.** Beige reads
  "content management"; this must read "reading room".
- **Accent:** exactly one — vermilion `#E8563F` — reserved for evidence-state (verified / reported /
  disputed / unverified). No second accent hue.
- **Paper as artifact, not chrome.** Cream `#F5EFE3` appears only *inside* a document reader, on the
  actual page being read — never as button or card fill.
- **Type:** `Playfair Display` / `Libre Caslon Text` for dossier titles; `Inter` for UI;
  `IBM Plex Mono` for dates, IDs, rights strings, dimensions. Serif display + mono metadata is what
  makes a record feel catalogued rather than "web".
- **Cards:** hairline `1px` rules, generous whitespace, **no rounded media corners** (kill
  `--radius:12px` on images), edge-to-edge photography. Museum = the object, not a rounded chip.
- **Motion:** one restrained reveal on image load (opacity + 8px translate, 180 ms). Nothing else.
- Delete `.atlas-chip.selected{background:#d7c897!important}` and every other hardcoded palette
  override at `index.html:26-41` and `index.html:392-396`. All colour must come from tokens.

**Acceptance:** no `!important` colour overrides remain; every foreground/background pair in the
light and dark themes passes **WCAG 2.2 AA** (≥ 4.5:1 body, ≥ 3:1 large text and UI borders);
`:focus-visible` is defined for every interactive element including `aside` nav, chips, cards, and
the lightbox; a theme token diff shows zero hardcoded hex outside the `:root` block.

#### W2 — Kill the concept art and make the hero a real object

- Delete `static/featured/*.png` **from the code path**, not the disk (keep for rollback).
  `index.html:379-390` (`atlasArt`) must stop being a second source of truth — the server's
  `/api/featured` is the only place a cover image is chosen.
- A cover is chosen by **QC score**, never by "we have a concept for it." If no verified asset
  exists for an event, the cover is **typographic**: the event name in the display serif over a
  rule, with the collection count. A typographic cover is honest and looks intentional.
- Give the two image-less events (numec, iran-contra) typographic covers immediately.
- Seed at least **one reviewed, rights-attributed asset** per JFK sub-collection
  (`1963-11-22`, `dealey-then-now`, `warren`, `fbi-secret-service`, `church-hsca`,
  `journalists-artists`) — six minimum, from the live APIs that already answer.

#### W3 — Build the derivative pipeline (this is the "no more horrible quality" fix)

New tables (migration script; never edit the live DB in place — use `BACKUP-DATABASE.bat` and
`PRAGMA integrity_check`):

```sql
CREATE TABLE media_derivatives(
  id TEXT PRIMARY KEY, collection TEXT NOT NULL, record_id TEXT NOT NULL,
  source_url TEXT NOT NULL, origin_sha256 TEXT, status TEXT NOT NULL,
  rights TEXT NOT NULL, license TEXT, error TEXT,
  width INTEGER, height INTEGER, aspect REAL, bytes INTEGER,
  dominant_color TEXT, blurhash TEXT, phash TEXT, dhash TEXT, sharpness REAL,
  qc_state TEXT NOT NULL DEFAULT 'unassessed', qc_reasons TEXT, qc_checked_at TEXT,
  created_at TEXT NOT NULL, fetched_at TEXT,
  UNIQUE(collection, record_id, source_url));
CREATE TABLE media_derivative_files(
  derivative_id TEXT NOT NULL, width INTEGER NOT NULL, format TEXT NOT NULL,
  bytes INTEGER NOT NULL, path TEXT NOT NULL, last_access_at TEXT,
  PRIMARY KEY(derivative_id, width, format));
CREATE INDEX idx_mdf_col_rec ON media_derivatives(collection, record_id);
CREATE INDEX idx_mdf_qc ON media_derivatives(qc_state, sharpness);
```

- **Library:** `Pillow` (already a dependency, `requirements.txt`) for encode; `libvips/pyvips`
  only if measured encode time becomes the bottleneck. Do **not** add `thumbor`/`imgproxy` — a
  second service is not justified at this scale.
- **Widths:** 320 / 640 / 1280 / 2560 in **WebP** (q=80) + AVIF for the hero only. Serve at
  `/deriv/{derivative_id}/{width}.webp` with `Cache-Control: public, max-age=31536000, immutable`.
  **Register the `/deriv` mount before the `/static` mount** (`app.py:53`) or FastAPI's first-match
  ordering will swallow it.
- **Placeholders:** `blurhash` (encode server-side via `halcy/blurhash-python`, decode in browser
  via `woltapp/blurhash`) plus a dominant colour extracted with Pillow. Store both on the row.
  Render `<img src>` behind a blurhash layer; swap on `load`.
- **Every `<img>` in the app gets** `width`, `height`, `decoding="async"`, `loading="lazy"` (hero
  excepted), `srcset`, and `sizes`. Zero CLS.
- **Worker:** a background thread (`queue.Queue` + `ThreadPoolExecutor(max_workers=2)`), **per-host
  concurrency 1 with a 2 s gap** — Wikimedia and LOC are public services and courtesy matters.
  All DB access is synchronous `sqlite3` and uvicorn runs a single worker, so a thread is correct
  and an asyncio task is not.
- **Pre-warm:** enqueue the 12 featured covers at boot; enqueue each `/api/discover` page's
  `preview_url`s after the page returns.
- **LRU:** 2 GB disk budget, evict least-recently-served derivative files, keep the parent QC row
  so re-derivation is metadata-only.
- **Integrity:** the worker fetches **thumbnails only** (Commons `/thumb/`, LOC `tile.loc.gov`
  IIIF at ≤ `pct:50`), never original records. `original_downloads` remains 0.

**Acceptance:** zero `<img src="http...">` in any gallery DOM (add a test for it); total bytes of
`/static/featured/*` referenced by any page < 1.5 MB (down from 10.2 MB); LCP < 1.8 s on loopback;
`/api/media/{collection}/{record_id}/derivatives` returns widths, bytes, dominant colour, blurhash.

---

#### W3.5 — URL normalization (do this FIRST — it is 40 lines and it is the whole "horrible quality" bug)

**This was measured on 2026-11-04 against the live service. It is not theoretical.**

A live probe of `GET /api/discover?q=Dealey Plaza Dallas 1963&provider=all&limit=60` returned
**147 results**, of which **52 (35 %) failed to fetch at all**:

| URL shape | count | measured result |
|---|---|---|
| `archive.org/services/img/{id}` | 50 | **HTTP 200 — but the image is a 180×134 video poster at 4–9 KB.** |
| `www.artic.edu/iiif/2/.../full/1000,/0/default.jpg` | 50 | **HTTP 403 — every single one.** |
| `thumb.wikimedia.org/.../960px-...` | 24 | OK, 48–782 KB |
| `upload.wikimedia.org/...` (no `/thumb/`) | 9 | OK, but this is the **original**, not a thumb |
| `tile.loc.gov/image-services/iiif/.../full/pct:25/0/default.jpg` | 14 | OK, **380 KB** |

**Three separate root causes, three separate fixes:**

**(a) The Art Institute adapter emits URLs that 403.** `www.artic.edu/iiif/2/{id}/full/1000,/0/default.jpg`
is the correct IIIF pattern, but the host rejects the request. Fix: build the AIC IIIF URL from the
API's `image_id` field rather than from a stored string, request `/full/400,/0/default.jpg`, and
**fall back to the AIC `/api/v1/artworks/{id}` `thumbnail` field** if IIIF still 403s. If neither
works, the result must carry `preview_url: null` and a `qc_reasons:["preview_unavailable"]` flag —
**never a URL that will 403 in the user's browser.**

**(b) Internet Archive previews are 180×134 video posters.** These are the tiny blurry images
currently filling the grid. Fix: IA results must be classified `media_type: "video"` and
**excluded from photograph grids by default**, rendered in a separate "Video & Broadcasts" lane
with a duration badge and a poster that is *explicitly* a poster. The operator asked for video
archives — but as video, not as 180px photographs pretending to be archival images.

**(c) Commons URLs arrive in two shapes and one of them is the original file.**
`upload.wikimedia.org/wikipedia/commons/d/d5/HowardBrennan.jpg` is the **full-resolution
original** (782 KB for "Motorcade on Main.jpg"). Fix: rewrite every Commons URL to its `/thumb/`
form at a fixed width — `upload.wikimedia.org/wikipedia/commons/thumb/{a}/{ab}/{File}.jpg/640px-{File}.jpg`
— and derive the hash path from the filename. Never store or render the original path for a grid.

**(d) LOC IIIF is being requested at `pct:25`, which is 380 KB.** The `pct:` syntax means
"percentage of the original," not "pixels." Fix: request **`/full/640,/0/default.jpg`** — absolute
pixel width, which IIIF servers scale to. Also strip the `#h=…&w=…` fragment the current adapter
appends; it is not part of the request and it caches wrong in some proxies.

**Write one function. Every provider routes through it:**

```python
def normalize_preview(url: str, provider: str, width: int = 640) -> tuple[str | None, list[str]]:
    """Return (derivative_url_or_None, reasons). Never return a URL that will fail."""
    if not url: return None, ["no_preview"]
    if "tile.loc.gov/image-services/iiif" in url:
        return url.split("/full/")[0] + f"/full/{width},/0/default.jpg", []
    if "artic.edu/iiif" in url:
        return url.rsplit("/full/", 1)[0] + f"/full/{width},/0/default.jpg", []
    if "thumb.wikimedia.org" in url or "upload.wikimedia.org" in url:
        # normalise host, ensure /thumb/, force width
        ...
        return thumb_url, []
    if "archive.org/services/img" in url:
        return url, ["video_poster_180px"]
    return url, []
```

**Acceptance:** for the query above, fetch-failure rate drops from **35 % to < 5 %**; no rendered
`<img>` is under 400 px wide; no `<img>` in a photograph grid is a video poster; a test asserts
every URL in `/api/discover` returns 200 when fetched.

#### W4 — Deduplicate properly (this is the "no repeat pictures" fix)

- **Library:** `imagehash` (pip `ImageHash`, BSD-2). Compute `phash` and `dhash` at
  derivative-build time.
- **Threshold:** near-duplicate when `phash` Hamming distance ≤ **6** (of 64) **and**
  `dhash` ≤ 6 — consistent with the existing `threshold=6` at `app.py:2212`/`app.py:2280`.
- **Cross-provider identity:** before hashing, canonicalise a record to a source identity key
  (`loc:item/2014632610`, `commons:File:Dealey_Plaza_on_November_22_1963.jpg`) and group on that
  first. This alone collapses the 12 verified LOC↔Commons pairs without any image download.
  Hashing is the second line of defence for visually identical records with different identifiers.
- **Series grouping:** LOC `pnp/<series>/<n>/` and Commons category membership collapse into
  **one series card with N frames**, not N near-identical cards.
- **Storage:** extend the existing `visual_hash_cache` (`app.py:2236`) rather than duplicating it.
  Band-split the 64-bit hash into 4×16-bit bands for O(1) candidate lookup instead of the current
  O(n²) pair loop at `app.py:2222-2226`.
- **UI:** a group shows the best-scoring frame; the card carries a **"N near-duplicates"** chip;
  clicking expands the group. A gallery toggle shows the hidden ones. Nothing disappears silently.

**Acceptance:** for the query `Dealey Plaza Dallas 1963` with `provider=all`, the 133 raw results
reduce to a set where **no two visible cards share an image**; the `commons:51199594` /
`commons:126517982` / `loc:2014632610` triple renders as one card with a 3-frame group chip.

#### W5 — QC as a gate, not a diagnostic

Today `/api/qc/assess?path=` needs a manual path and scores `min(100,(w*h)/50000)` — a resolution
proxy, not a quality judgment. And `/api/integrity/duplicates` only inspects rows in `assets`,
which is empty, so it always reports `inspected:0`.

Replace with a real QC pass that runs at **discovery ingest**, **asset upload**, and **cover
registration**. Checks, in order:

1. **URL liveness** — HEAD, 2xx, `Content-Type: image/*`. (Several `candidates.preview_url`s
   currently point at `upload.wikimedia.org/thumb.jpg` and `tile.loc.gov/preview.jpg` shapes that
   **404**. Verify every URL at ingest.)
2. **Resolution floor** — `min_edge ≥ 800` **and** `megapixels ≥ 0.5`.
3. **Aspect sanity** — `0.25 ≤ w/h ≤ 4.0`.
4. **Byte budget** — ≤ 400 KB per grid derivative.
5. **Perceptual duplicate** — phash ≤ 6 against both `assets` and `media_derivatives`.
6. **Series grouping** — LOC call-number / Commons category → `qc_series_id`, `qc_series_size`.
7. **Caption and credit completeness** — creator, date, rights, source URL present.
8. **Relevance to `event_id`** — title/geo/entity overlap against the event's own terms.

**Sharpness:** variance of the Laplacian (`scikit-image` or a 9-line Pillow/NumPy implementation).
Do **not** pull `IQA-PyTorch` — torch is a large lift for one metric.

**Write back:** `qc_state ∈ {pass, warn, quarantine, reject}`, `qc_reasons` (JSON array),
`qc_checked_at`, `qc_version`, plus every measured field above.

**Enforce it:** `qc_state='quarantine'` **never renders**. `warn` renders with a visible chip
(*"Low resolution — source-limited"*) and a placeholder-only mode. The gallery, the hero, and the
Atlas cover all read `qc_state` — one rule, three places.

**Acceptance:** `qc_state` appears in the gallery DOM for every card; no quarantined asset is
reachable by any rendered path; `/api/integrity/summary` reports non-zero `inspected` for the
first time.

#### W6 — Real infinite scroll, real speed

- **Endpoint:** `GET /api/gallery?cursor=<b64>&limit=48&workspace=&media_type=&rights=&q=&dupes=1`
  → `{items, next_cursor, has_more, total}`.
- **Keyset pagination only — never `OFFSET`.** Sort `created_at DESC, id DESC`; cursor is
  `base64("created_at|id")`; predicate `WHERE (created_at, id) < (?, ?)` (SQLite ≥ 3.37 row
  values; Python 3.12 ships it). Index: `(is_test, created_at DESC, id DESC)`.
- **Add `assets.is_test` as a boolean** and backfill it. Replace the leading-wildcard
  `source_name NOT LIKE '%Test only%'` at `app.py:498`, which is not sargable.
- **Frontend — do NOT introduce a bundler.** 12 ops scripts in `50-OPS/visual-archive/` regex-patch
  `index.html` by content; a build step breaks all of them. If you later want one, use **esbuild**
  (single binary, zero-config), not Vite or webpack.
  1. `IntersectionObserver` sentinel after the grid → fetch next cursor → **append** cards.
  2. `content-visibility:auto; contain-intrinsic-size: 0 320px;` on cards.
  3. **DOM cap of 300 live nodes**, dropping from the top.
  4. **`render()` must not run during scroll** — `index.html:193` replaces `#content` wholesale and
     would destroy appended nodes. Append into the grid container directly.
  5. Uniform aspect-ratio cards (we now know w/h from QC) so windowing is tractable — the current
     masonry (`index.html:95`) makes true virtualisation impractical.
- **Async discovery:** `/api/discover` must **never block on the network**. Return cached results
  immediately with `pending: true` and refresh in the background. Cold path is currently 1,422 ms.
- **Payload:** `/api/atlas` currently ships `groups` (34 KB) **and** `items` (32 KB) **and**
  `research_leads` (8 KB) where `items` is a flatten of the other two — the client only reads
  `groups` (`index.html:405`). Drop `items`; gzip the rest (→ ~2.6 KB).
- **Caching, tiered:**
  - HTTP: `/` → ETag + `Cache-Control: no-cache, must-revalidate` (revalidate, **not** `no-store` —
    `no-store` at `app.py:469` is what forces a 97 KB re-send every load). `/static/*` and `/deriv/*`
    → long-lived + immutable.
  - In-process TTL: `cachetools.TTLCache` for stats / events / sources / featured / atlas / providers.
  - Disk tier: `grantjenks/python-diskcache` for hot endpoints across restarts.
  - Connector HTTP cache: `requests-cache` with ETag/Last-Modified revalidation, so repeated
    Commons/LOC/IA searches don't re-hit the wire.
  - **Invalidation:** a `DATA_VERSION` integer in a `meta` table, bumped by every write to
    `assets`/`candidates`/`articles`/`media_derivatives`. Cache key = `(path, query, DATA_VERSION)`
    → one atomic invalidation, no stale reads.
  - Materialized `gallery_page_cache` for the first 5 pages per workspace.
- **Resilience:** `tenacity` for retry with exponential backoff + jitter; `pybreaker` per upstream
  host so one dead archive doesn't slow the whole response. `requests-cache` above them.
- **Commons client:** replace the hand-rolled `urlopen` against the Commons API with
  `mwclient/mwclient` — maintained, correct pagination.

**Acceptance:** cold page load < 1.2 s; route change < 150 ms; infinite-scroll batch p95 < 120 ms;
`/api/discover` returns < 200 ms warm with `pending` semantics; scrolling 500 records never
replaces `#content`; a test asserts the literal string `OFFSET` does not appear in the gallery
SQL.

#### W7 — Restructure the information architecture: features, then sub-features

The data already has this structure and the UI hides it. `/api/events/jfk/collections` returns
exactly six sub-collections — `1963-11-22`, `dealey-then-now`, `warren`, `fbi-secret-service`,
`church-hsca`, `journalists-artists`. That is "features then sub-features." The operator's stated
minimum standard (source conversation turn 31): **"the event → collections to be the minimum
standard for each and every event."**

Replace the flat 12-button aside (`index.html:165-181`) with four top-level spaces:

| Space | What it is | Sub-structure |
|---|---|---|
| **EXHIBIT** | The museum front door | Theme (8 Atlas lanes) → Dossier → Sub-dossier (the 6 collections) → Object → Document |
| **ARCHIVE** | The finding instrument | Search → faceted results wall → Series (collapsed call-number groups) → Item. **Article Finder lives here.** |
| **DOSSIE** | The 67 events | Event → Collections → Records → Sources. **Authenticity and Spatial become panels inside a dossier**, not peer tabs. |
| **STUDIO** | Operator | Import, Queue, Local Index, Sources, Health |

- **Archive Map, Authenticity, Spatial stop being top-level tabs** — they are views of a dossier.
- Add a **breadcrumb** and a **back stack**. The current nav has no hierarchy at all.
- Give every event the same six-collection skeleton, populated or explicitly empty.
- Recreations get their **own isolated lane** at every level, always labelled.

**Acceptance:** every one of the 67 events exposes `/api/events/{id}/collections` with the same
shape; a new event can be added with a schema-mandated collection list; no top-level nav item
exists for a *view mode*.

#### W8 — Surface the text layer and wire Article Finder

- `/api/text/search` and `/api/phrase-timeline` have **zero UI**. Build:
  - an **Articles & Quotes** group in the global search results (the backend already returns it),
  - a **Documents** surface under Dossier → Sub-dossier, showing articles, quotes, and claims for
    that collection,
  - a **phrase timeline** chart (ECharts is already vendored in `WNE-Nexus/current/web/node_modules/echarts`)
    rendering the year buckets from `/api/phrase-timeline`.
- **Bring Article Finder up.** `SyncRepo/services/article-finder/mission_api.py` exposes
  `/health`, `/capabilities`, `/incidents`, `/articles`, `/events`, `/coverage`, `/storyengine?job=`
  on **port 18889** — currently **not running**. Start it, then have Visual Archive consume it
  read-only.
- Define the contract: Visual Archive sends `event_id` + collection scope; Article Finder returns
  articles/quotes/claims with source URLs, Wayback status, and evidence state; Visual Archive
  renders them as first-class objects under the collection's **Documents** tab. **Do not**
  re-implement Article Finder's logic inside Visual Archive — the operator explicitly asked to
  *avoid overlap* (source conversation turn 47).
- **Then source the other engines.** `Story Engine`, `Timeline`, `Wiki`, `Alexandria`, `Obsidian`
  are peers in `SyncRepo/services/`. Publish the Visual Archive manifest (already at
  `app-manifests/wne-visual-archive.json`) and let Mission Control dispatch. Update
  `SyncRepo/contracts/visual-archive-manifest-v1.json` with the new endpoints.

**Acceptance:** searching "Warren Commission" in the UI returns articles and quotes, not just
events; a collection's Documents tab renders without a console error; Article Finder on 18889
answers `/health`; the manifest lists every new endpoint.

#### W9 — Archives: connect what was promised, be honest about what was not

The operator was promised **"all the relevant HQ/HD vaults in the world."** Reality:

- **Live API (5):** Library of Congress, Wikimedia Commons, Internet Archive, Art Institute of
  Chicago, Cleveland Museum of Art.
- **Key required, inactive (2):** Europeana, Smithsonian Open Access.
- **Catalog-link only (17):** NARA, FBI Vault, Naval History, DVIDS, Sixth Floor Museum, Portal to
  Texas History, Mary Ferrell, King Center, Schomburg, NLI, UN, IWM, British Pathé, C-SPAN, AP,
  Getty, and one more.

The link registry already lists **67 sources** — a good map. The gap is that most are links, not
connectors. Priorities:

1. **Turn on Europeana and Smithsonian** — they need API keys. Get them, put them in `lan_config.json`
   / env, wire them into `/api/discover/providers`.
2. **Add real connectors for the highest-value four:** NARA Catalog API v2, FBI Vault, Sixth Floor
   Museum eMuseum, Portal to Texas History (UNT). All four are documented in `link_registry.json`.
3. **Prioritise IIIF.** LOC and Europeana expose IIIF Image APIs — request the size you need
   (`full/640,/0/default.jpg`) instead of `pct:25` at 1840 px. This single change fixes most of
   the "low res / slow" complaint without any local cache.
4. **Fix the Art Institute problem.** `excluded_low_relevance` reports **0** and AIC returns
   Magritte for "Dealey Plaza", ranked *above* real photographs. Either implement real relevance
   scoring or move AIC/Cleveland out of `provider=smart` entirely and behind an explicit
   "Include art museums" toggle with its own lane. The operator asked for art as its own
   sub-feature, not mixed into evidence search.
5. **Add a source-coverage dashboard** — the operator asked for this explicitly (source
   conversation turn 57). Per source: connected / key-required / research-link-only / collections
   covered / collections lacking suitable imagery. This is the honest answer to "are the archives
   all there?"
6. **Mark Wayback-recovered links** in the registry and wire `/api/wayback/recover` into ingestion.

**Acceptance:** `/api/discover/providers` shows 12+ `mode:"api"` entries; Europeana and Smithsonian
are `active:true, configured:true`; the coverage dashboard renders per-source status; no art
museum result appears in an evidence collection without the art lane being explicitly enabled.

#### W10 — Accessibility, semantics, and the polish pass

- `role="dialog"` + `aria-modal="true"` + Escape-to-close + focus trap + focus restore on the
  lightbox (`index.html:366-372`). Currently none of these exist.
- `aria-current="page"` on the active nav item. Nav buttons announce their destination.
- `atlas-cover` is a `<div onclick>` (`index.html:409`) — not keyboard reachable. Make it a
  `<button>`.
- `<img>` `alt` text must describe the *evidence*, not the file ("Mary Moorman, Dealey Plaza, 22
  November 1963 — Elm Street witness photograph") — not "Illustrative concept art; not historical
  evidence" repeated 12 times.
- `aria-busy` on the grid while a page is in flight; announce result counts to screen readers.
- Consistent empty states: **one** pattern, used by Gallery, Collections, Atlas lanes, and Search —
  stating what is there, what is pending, and what to do next.
- Subtle accent work and inline SVG iconography (the operator asked for "SVGs, accent colors
  subtle"): 1.5px stroke, `currentColor`, `aria-hidden`, no emoji glyphs.
- Run `browser_lighthouse` on the live service. Target: Accessibility ≥ 95, Best Practices ≥ 90.
  Fix the light-theme contrast failures found in `.atlas-status` (1.48:1), `.atlas-item p`
  (2.17:1), `.atlas-foot` (2.32:1).

**Acceptance:** Lighthouse accessibility ≥ 95 on the live service; every interactive element has a
visible focus ring; the full keyboard path from search → card → lightbox → close works without a
mouse.

---

### GLOBAL CONSTRAINTS

- **Do not break the 62 passing tests.** Two will break *by design* — fix them in the same commit:
  `tests/test_v26.py` asserts `CATALOG_CACHE_SECONDS == 600` (introduce a separate
  `DISCOVERY_CACHE_SECONDS` rather than mutating the asserted constant), and
  `tests/test_v25.py::test_local_hash_cache` must be extended to assert phash and the new
  `media_derivatives` table alongside `visual_hash_cache`.
- **New test files** under `…\tests\`: `test_cache_headers.py`, `test_gzip.py`,
  `test_gallery_keyset.py`, `test_derivative_integrity.py`, `test_no_remote_image_in_gallery.py`,
  `test_cache_invalidation.py`, `test_dedupe.py`, `test_worker_nonblocking.py`,
  `test_qc_gate.py`, `test_ia_structure.py`.
- **Work against the live DB copy, never the live DB.** `BACKUP-DATABASE.bat` before every
  migration; `PRAGMA integrity_check` after; row counts must match
  (67 events / 19 sources / 4 assets / 7 candidates / 46 articles / 53 quotes / 2 claims).
- **Keep the 12 ops patch scripts working.** If you restructure `index.html`, update
  `va_index_working.html` in `50-OPS\visual-archive\` and the `patch_*.py` regexes together, and
  re-verify `deploy_va.py` round-trips.
- **Restart discipline:** `restart_va.ps1` kills port 18904 and relaunches uvicorn. Confirm
  `GET /health` returns `{"status":"ok","app_id":"wne-visual-archive"}` before claiming anything.
- **Ship one release at a time.** v3.0 = W1–W6 (theme, evidence, derivatives, dedupe, QC, speed).
  v3.1 = W7–W8 (IA, text layer, Article Finder). v3.2 = W9–W10 (archives, a11y). Update
  `RELEASE-NOTES-v3.0.md` and the manifest version on each.
- **No fabricated capability.** If a connector cannot be built because it needs a credential you do
  not have, wire the UI state for "awaiting credential" and say so in the release notes. Do not
  mark it connected.

---

### OUTPUT FORMAT

Deliver, in this order:

1. **A diagnosis table** — the seven root causes above, each with: `file:line`, the measured
   evidence, and the exact change that resolves it. Mark anything you could not verify as
   UNVERIFIED.
2. **A workstream plan** — W1–W10 with day-by-day sequencing, the risk of each step, and the
   test that proves it. Note dependencies explicitly (W3 must land before W5 and W6 can be trusted).
3. **The code changes**, in dependency order, each with a short rationale and the test that
   accompanies it. Real diffs, not sketches.
4. **A verification report** — measured before/after for: cold page load, route change, gallery
   batch p95, LCP, total bytes of first-load images, number of visible duplicate images in the
   `Dealey Plaza` query, number of quarantined assets, Lighthouse accessibility. **Every number
   must come from a measurement you actually ran.** If you did not measure it, print `NOT MEASURED`.
5. **A release note** for `RELEASE-NOTES-v3.0.md` — what changed, what is still missing, what
   requires the operator's action (API keys, approvals, decisions).

---

### EDGE CASES TO HANDLE EXPLICITLY

- **A query returns 133 results, 50 of them art paintings and 50 video clips.** Relevance filtering
  must run before ranking, and media-type filtering must be a visible control, not a silent drop.
  An evidence search for a photograph must not return a Magritte.
- **The same photo from three providers.** Group by source identity first, hash second.
- **A 4.3 MB LOC original.** Never fetch `pct:100` for display. Request `pct:50` max for a
  derivative, `pct:25` for a card.
- **Edge case — a provider is down.** `pybreaker` opens the circuit; the response returns
  `errors:["nara"]` and the UI shows *"National Archives unavailable"* — the page still renders.
- **Edge case — a preview URL 403s or 404s.** Measured: **35 % of `/api/discover` results failed
  to fetch** (all 50 Art Institute URLs 403'd; the `candidates.preview_url` shapes
  `upload.wikimedia.org/thumb.jpg` and `tile.loc.gov/preview.jpg` 404 outright). Never ship a URL
  you have not verified. A record whose preview cannot be fetched renders as a **typographic
  placeholder card** with its title, source, and rights — not a broken-image icon. Implement
  `onerror` → fall back to the blurhash/dominant-colour block, then to the typographic card.
- **Edge case — the preview is a 180×134 video poster.** Internet Archive returns posters for
  video items. These are not photographs. They must be routed to the video lane, never rendered
  in a photograph grid.
- **Edge case — a preview is the 4 MB original.** Commons `upload.wikimedia.org` paths without
  `/thumb/` are originals. Rewrite to `/thumb/` before rendering.
- **A cold provider (1.4 s).** Serve cached results with `pending: true`; never block the route.
- **Zero verified assets for a collection.** Show the honest empty state. Do **not** fall back to
  concept art.
- **Rights unknown.** Render with a rights-unknown badge; never assume public domain.
- **A near-duplicate that is genuinely distinct** (two photos of the same person, same day). The
  group chip and the reveal toggle exist for this case. Never auto-delete.
- **An event with no sub-collections.** The schema requires the six-collection skeleton; a missing
  collection renders explicitly as empty, not as a broken accordion.
- **Windows Defender.** File I/O on `M:` is scanned. Keep derivative cache reads batched, and never
  fsync per image in a hot loop.
- **Two people in the gallery at once.** The `discoveryResults` array and `render()` are global
  mutable state (`index.html:193`, `index.html:235`). Guard against interleaved responses racing
  the DOM.

---

### ONE LAST THING

The operator's words: *"i want it showcased like a museum and it gives you a feeling."*

A museum archive is not a CMS with a nicer theme. It is a **reading room**: a dark, quiet surface
where one photograph is enormous, the metadata is a whisper beside it, and the other 66 events are
one gesture away. The failure mode to avoid is beige is not a colour problem — it is a **density**
problem. Too many things at once, none of them large. Fix the density and the colour follows.

---

## PART 2 — THE 10 GITHUB SUGGESTIONS

Every repository below was verified against the GitHub API on 2026-11-04. Star counts are exact at
that fetch. **None are invented.** Licenses are called out where they constrain what you can do.

### The 10 to adopt

| # | Repository | ★ | License | What it solves for you | Where it lands |
|---|---|---|---|---|---|
| 1 | **`JohannesBuchner/imagehash`** | 3,884 | BSD-2 | **"Why so many repeated pictures?"** pHash + dHash + crop-resistant hashing with Hamming-distance comparison. ~40 lines, no new service. Store both hashes on the asset row. | W4, W5 |
| 2 | **`python-pillow/Pillow`** (already a dep) + **`libvips/pyvips`** | 13,967 / 816 | HPND / MIT | **"Why some with horrible quality?"** WebP/AVIF derivatives at 4 widths, dominant-colour extraction, Laplacian sharpness. Pillow is already imported; pyvips is the speed lever if encode becomes the bottleneck. | W3, W5 |
| 3 | **`woltapp/blurhash`** + **`halcy/blurhash-python`** | 17,085 / 97 | MIT | **"I want it fast… feeling good."** 28-byte LQIP stored on the row, decoded in the browser. Kills the gray-box flash and the layout shift. | W3 |
| 4 | **`long2ice/fastapi-cache`** | 1,865 | Apache-2.0 | **The ETag/304 requirement, solved.** Emits `ETag` + `Cache-Control`, returns 304 on `If-None-Match`. Replaces `no-store` at `app.py:469` so UI fixes ship *and* the 97 KB page isn't re-sent. | W6 |
| 5 | **`grantjenks/python-diskcache`** | 2,916 | Apache-2.0 | The **disk cache tier** FastAPI caching lacks. TTL + eviction, no Redis, survives restarts. | W6 |
| 6 | **`requests-cache/requests-cache`** | 1,503 | BSD-2 | **Stops hammering Commons/archive.org.** Honours ETag/Last-Modified, SQLite-backed. Pairs with the retry layer below. | W6 |
| 7 | **`jd/tenacity`** + **`danielfm/pybreaker`** | 8,818 / 699 | Apache-2.0 / BSD-3 | **"Cache if you have to fake it" — honestly.** Tenacity = retry with backoff+jitter. Pybreaker = stop hammering a source that's already down, so one dead archive doesn't cost you 1.4 s. | W6, W9 |
| 8 | **`mwclient/mwclient`** | 348 | MIT | Wikimedia Commons is one of your biggest sources. A maintained client beats hand-rolled `urlopen` + ad-hoc pagination. | W9 |
| 9 | **`openseadragon/openseadragon`** (+ **`dimsemenov/PhotoSwipe`** 25,297, MIT) | 3,533 | BSD-3 / MIT | **The single biggest "museum vs CMS" lever.** Deep zoom into a 6000 px archival scan with tile-level loading is what makes a photo archive *feel* like an archive. PhotoSwipe is the framework-free lightbox. | W1, W3 |
| 10 | **`TanStack/virtual`** — use `@tanstack/virtual-core` | 7,185 | MIT | **Windowing for endless scroll.** `virtual-core` is the framework-agnostic build — the only viable option for your vanilla-JS frontend. Do **not** take the React package; there is no React here. | W6 |

### Strongly recommended, second wave

| Repository | ★ | License | Why |
|---|---|---|---|
| **`ProjectMirador/mirador`** | 622 | Apache-2.0 | **Synced side-by-side comparison.** Your 67 events are inherently comparative — "photo A vs. the later claim about photo A" is the core editorial move. Vendorable (Apache-2.0). |
| **`annotorious/annotorious`** | 869 | BSD-3 | **Draw-a-region QC.** Annotating rectangles directly on an image via W3C Web Annotation. This is how an editor flags "this is the actual evidence" vs. surrounding context. Vendorable (BSD-3). |
| **`tailwindlabs/tailwindcss`** | 98,064 | MIT | The cheapest path off "beige CMS". Build-time CSS, no framework runtime, no React migration. |
| **`scikit-image/scikit-image`** | 6,632 | BSD-3 | Laplacian sharpness for blur detection, without pulling in torch. Do this *before* `IQA-PyTorch`. |
| **`lokesh/color-thief`** | 13,663 | MIT | Dominant-colour placeholder; v3.5 adds OKLCH swatches. |
| **`cachetools/cachetools`** | 2,796 | MIT | In-process TTL cache for stats/events/featured/atlas. |
| **`WordPress/openverse`** | 502 | MIT | Multi-source CC-licensed media aggregator with license metadata. A second discovery path beyond your hand-rolled adapters. |
| **`motiondivision/motion`** | 34,879 | MIT | Museum-grade transitions. Framer Motion → `motion`; has a vanilla `animate()` API. Cosmetic — do after the gallery is right. |

### Reference projects to copy patterns from (not to vendor)

Most are copyleft. Copy the *design*, not the code.

| Project | License | The specific pattern worth stealing |
|---|---|---|
| **`omeka/omeka-s`** | GPL-3.0 | Typed-value metadata + site/resource/item separation. Copy the *schema idea*: Event → Item → Media → Rendition, with typed value slots for rights and evidence grade. |
| **`MukurtuCMS/Mukurtu-CMS`** | GPL-3.0 | Storylines over a shared media pool. **This is the fix for "is this real evidence or concept art"** — grade per storyline, not per asset. One media table, N editorial views. |
| **`internetarchive/bookreader`** | AGPL-3.0 | Thumbnail rail + search-inside-the-image. Your cross-archive search should highlight the match *on the photo*, not only in a list. |
| **`UniversalViewer/universalviewer`** | MIT | Chrome-free viewing surface + URL-as-state. Your QC state should be deep-linkable per image, not per session. |
| **`hypothesis/h`** + **`hypothesis/client`** | BSD-2 | Anchored, threaded evidence discussion. Anchor every claim to the exact image region and thread the disagreement. |
| **`europeana/api2`** | EUPL-1.2 | Rights as a first-class, source-attributed field (EDM). Copy the *rights-statement* pattern; aggregate upstream, never copy images locally without a rights trail. |
| **`IIIF/api`** | spec | The canonical image-delivery + derivative contract. Adopt it as your internal `media_derivatives` contract so LOC/Europeana fit without special-casing. |

### License flags

`typesense/typesense` is **GPL-3.0** as of v31 (older tags were Apache-2.0) — avoid for now.
`meilisearch/meilisearch` is MIT **plus a BUSL rider** — read before self-hosting.
`jjjake/internetarchive` and `internetarchive/bookreader` are **AGPL-3.0** — network copyleft
matters if you ever host them.
`greensock/GSAP` ships **no LICENSE file**.
`IQA-PyTorch` is Apache-2.0 but pulls torch — use scikit-image first.

---

## PART 3 — WHY THE APP LOOKS NOTHING LIKE THE CONCEPT

You asked to compare "how it looked like it was going to look" against "how it does." Here is the
gap, sourced from the shared conversation (`chatgpt.com/share/6aeb02ba-ce60-83ea-bd9f-289b67b8a619`,
62 user turns, decoded) and from the running service.

### What you asked for, in order

| Turn | Your request | What shipped |
|---|---|---|
| 1 | Free, high-quality JFK / Dealey Plaza picture databases — then and now | Six collection *scopes* exist as strings. `asset_count: 0` on all six. |
| 2 | Ingestion + gallery interface, era and category filters, rights, dedupe, original-resolution downloads, camera positions, Obsidian export | Filters exist as radio buttons with **no handler** (`index.html:245`). Dedupe exists but runs on an empty table. |
| 3 | The same depth for USS Liberty, FLLF/Dean, USS Cole, OKC, 1948 Israel, MLK, RFK, Malcolm X, Pollard, Lewinsky, Charlie Kirk, Bernadotte, King David, Beirut, Ruby, Lansky — plus video | 67 events exist as *rows*. **Every one has `asset_count: 0`.** Video: `video: 0`. |
| 4–5 | "Do all." Batch-select ~50 and fetch them | Batch approval UI exists in the DOM; the pipeline it feeds was never built. |
| 6–13 | Article sets, buried/unreported material, Israel tech-transfer events, quotations, contradictions | 46 articles + 53 quotes ingested. **Never rendered — zero UI references.** |
| 17 | "Focus on the visual archive first" | Correct call. It is the deepest vertical slice. |
| 19 | **"I want it finding stuff. It keeps auto loading nearly infinite other pictures."** | `initDiscoveryScroll()` is an **empty stub**. A "Load more" button instead. |
| 20 | **"I want it to look like the UI you posted."** The screenshot was `background="#0B1422"`, blue accents, dense gallery | Shipped **cream**. |
| 21–22 | "How many catalogs are you pulling from?" → "Implement all of them." | **5 live APIs** out of 24 listed. 17 are catalog links only. |
| 24 | Exhaustive per-event archive mapping; which need API keys; automate it | 67-source link registry built. **No coverage dashboard. No key automation.** |
| 25 | GPS, spatial, 3D/VR data for this mission | Spatial endpoints exist. No VR export shipped. |
| 28–29 | "Is this picture real?" → "If there are recreations, isolate them." | Concept art is labelled but **fills the covers**. Recreations are not isolated. |
| 31 | **"Event → collections is the minimum standard for each and every event."** | Implemented for JFK only. |
| 37–38 | "What is all the Art Institute of Chicago stuff?" → "Fix that, put in a semantic search." | AIC still returns Magritte for Dealey Plaza. `excluded_low_relevance: 0`. **No semantic search.** |
| 44 | Rename away from "Discovery"; check for overlap and unique purpose | Renamed to Visual Archive. Overlap with Article Finder **still unresolved**. |
| 57 | "Vis archiv this is now you. Map the next deploy." | v2.9 shipped. |
| 59 | **"It searches so slow. It used the lowest quality images first. Make them all look like you did on the concept. Make them big, prominent, sharp, best first to see. All the albums with their respective collections."** | Search is **1,422 ms cold**. LOC cards load at 1840 px / 380 KB. Best-first ranking: **not implemented** — results are sorted by "has a preview_url," which is every row. |
| 60 | "Make it faster and insanely beautiful, hi-res images" | Still 10.2 MB of cover PNGs. Still cream. |
| 62 | **"Preload those same images you had earlier. Super hi-def, modern, prominent. Get access to all the vaults. Do a QC check and pull it forward. Store the best one of each lane local. Find more archives. Better tech. Faster. Higher def. More access. More vaults. APIs/Gits/etc. UX/UI overhaul. Put polish on it. SVGs. Accent colors subtle. All the relevant HQ/HD vaults in the world."** | **Almost none of this shipped.** No preload. No QC gate. No local best-of-lane store. No new vaults. No SVG iconography. No UX overhaul. The handoff was created but never executed — the conversation ends with the handoff being *described*, and the last two turns are the operator's requests and a "retry" after a failure. |

### The honest summary

The conversation promised a **photographic research collection** and shipped a **catalog search
interface over an empty database.**

- 67 events. **0 assets. 0 images. 0 video.**
- 12 "featured" boards. **10 are AI concept art**, 2 have no image at all.
- 46 articles and 53 quotes ingested. **Zero rendered.**
- 5 live archive connectors out of 24 listed.
- 62 tests passing, and they pass because they test scaffolding integrity — not because the
  product does anything.
- The visual design drifted from dark navy to cream in a single untracked patch script, 8 hours
  after the intended palette was written, contradicting the README.

The core error is not visual. It is that **the app was architected around a search box instead of
around the photograph.** Everything downstream — concept art as covers, empty galleries, native-
resolution remote loads, no dedupe, no QC, no infinite scroll, no text UI — follows from that one
decision. W1–W10 in the prompt above rebuilds it around the object, and the object is a real
archival image with rights, provenance, and a place in the hierarchy.

**Ship W1–W6 first.** A dark, fast, deduplicated, QC-gated gallery with one real photograph per
JFK collection will make every other request feel answered.
