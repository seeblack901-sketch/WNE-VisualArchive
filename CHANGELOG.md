# Changelog

## 2.9.0 — build 2026-12-31 (WNE Cite — evidence-grade citations, Evidence Pack, KPI scoreboard)

### Added
- `cite.py` — citation id scheme `wne:va:<kind>:<id>`, Chicago / MLA / APA / WNE-script / credit-line /
  permalink formatters, `cite_checks` table.
- `/api/cite/{id}` (+ `?style=`), `/api/cite/{id}/formats`, `POST /api/cite/{id}/check`,
  `GET /cite/{id}` (printable HTML citation card) — photos (derivative + local pick), quotes,
  articles, claims, case records, nexus events, videos, keyframes.
- `GET /api/evidence-pack/{event_id}?format=md|json` — claims, quotes with locators, photos with
  rights/licence/source/cite id, articles, case records, videos, rights summary.
- `GET /api/kpis` — scoreboard: events by readiness level (same 11 dimensions as readiness),
  galleries, documents, quotes, claims, videos, keyframes, case records, nexus, jobs, cite checks,
  live sources.
- UI: gallery lightbox **❝ Cite this** modal (formats + copy + citation card + cite-check),
  **Evidence pack ↗** button in gallery hero, **Scoreboard** panel on Health & Docs.
- Gallery payloads now carry `cite_id`; crawled gallery items expose their derivative `id`.
- `tests/test_cite.py` (6 tests) — suite 142 passed, 1 skipped.

### Notes
- Cite-check verifies source URL reachability (HTTP status) and local sha256 presence; no
  automatic Wayback snapshot yet.

## 2.9.0 — build 2026-12-31 (Gallery curation & framing pass)

## 2.9.0 — build 2026-12-31 (Gallery curation & framing pass)

### Fixed
- **Sharpness was 0 for every container-built derivative**: `sharpness()` imports numpy, numpy was not in
  the image → QC could only `warn` → the Commons harvest put documents, floor plans, modern snapshots and
  near-duplicates into the galleries. `numpy>=1.26` added to requirements.
- Gallery cards used `object-fit:cover` at 210px height (heads/edges cropped) → `object-fit:contain` on a
  dark matte, 220px: the whole photograph is in the frame.

### Added
- `media_pipeline.curate_candidate()` + `white_ink_fraction()`, `norm_title()`, `hamming_hex()`: turns a
  derivative into pick/reject with reasons and a score — documents (.pdf/.djvu/(page N)/doc words),
  page-like scans (white ≥ 0.45), too small (edge < 550 or < 0.30 MP), bad frame (aspect > 2.6/< 0.38),
  soft (sharpness < 150), modern context keywords / post-event years, duplicates.
- `build/curate_gallery.py` (dry-run + `--apply`): re-measures sharpness, re-runs `assess_quality`,
  curates all gallery rows, collapses near-duplicates per event (normalised title + pHash ≤ 10 /
  dHash ≤ 8), writes `gallery_state` / `gallery_score` / `gallery_reasons` (new columns, auto-migrated).
- `_gallery_load` now only shows `gallery_state='pick'` rows, best score first; zero-photo events are
  hidden from the gallery index.
- `_job_commons_harvest` runs the curation gate per item before counting it as accepted.

### Data
- 275 gallery candidates re-measured → **107 picked, 168 rejected**; galleries **272 → 140 photographs**
  across 17 events (JFK 80 → 25, USS Liberty 15 → 7, MLK 24 → 16, Israel 1948 14 → 4, NUMEC and
  government-influence now 0 and hidden). Local curated picks (JSON) untouched.

## 2.9.0 — build 2026-12-31 (UI/UX pass)

## 2.9.0 — build 2026-12-31 (UI/UX pass)

### Added
- **Sources & Connectors page** (`nav('sources')` → `renderSources`): 9 live discovery adapters with
  active badge, catalogue-link/key-required sources, WNE peer probe results, full 68-entry link
  registry with live filter box.
- **Health & Docs page** rewritten: current build summary, evidence discipline, live sources & job
  counts (links to Sources), link/provider health, documentation list + OpenAPI link.
- **Discovery quick chips** (Try: JFK Dallas 1963 · Kennedy assassination · Dealey Plaza · Lee
  Harvey Oswald · USS Liberty · Malcolm X · MLK assassination · Watergate).
- **Global search** now also returns Gallery photos, Case records, Video & Film titles and Nexus
  leads (API `/api/search` extended with `gallery`, `cases`, `videos`, `nexus`); dropdown sections
  link to the event/video/nexus pages.
- `.event > small` block styling so source cards read cleanly.

### Fixed
- Discovery searches submitted while a previous fetch was in flight were silently dropped
  (`discoveryBusy` guard) — now queued (`discoveryQueued`) and run when the current fetch finishes.
- `GET /api/archive-map` returned 500 in Docker (`data/archive_map.json` lives outside the volume) —
  the image now ships `archive_map.json` at `/app/archive_map.json` and the endpoint falls back to it.
- Build failure root cause: C: reached 0 GB free again (Docker build layers + 107 GB VHDX, 82 GB
  pagefile); builder cache pruned before rebuilds. Watch `Get-PSDrive C` before building.

## 2.9.0 — build 2026-12-31 (source expansion: Commons, Openverse, LOC Pictures, Flickr, Smithsonian)

## 2.9.0 — build 2026-12-31 (source expansion: Commons, Openverse, LOC Pictures, Flickr, Smithsonian)

### Added
- `connectors.py` — live source connectors returning discovery-shaped entries:
  Openverse (`api.openverse.org`), Flickr public feed (tag-based), LOC Prints & Photographs
  (`loc.gov/pictures/search`, skips not-digitized placeholders), LOC `/photos/` with fallback,
  Smithsonian Open Access (key or `DEMO_KEY`), and Wikimedia Commons search with retry +
  curated-category fallback on 429 / "cirrussearch-too-busy" (even when returned as HTTP 200 `error`).
- `commons_categories.json` — per-event Wikimedia Commons categories verified against the
  `categoryinfo` API (JFK 7 categories incl. Dealey Plaza, TSBD, Lee Harvey Oswald, Zapruder film, Jack Ruby).
- Endpoints: `GET /api/commons/categories`, `GET /api/commons/category`, `POST /api/commons/harvest`
  (job `commons_harvest`): downloads category thumbnails (≤1280 px, never originals) through the
  media_pipeline QC gate + near-dupe check into the event gallery (`provider='commons'`).
- Discovery: new live providers `locpictures`, `openverse`, `flickr`, plus `smithsonian` via DEMO_KEY
  fallback; smart mode searches loc, locpictures, commons, internetarchive, openverse; `all` adds
  flickr, smithsonian, art museums. `GET /api/discover/providers` reports active/configured per source.
- UI: provider selector lists the new sources; "All live catalogs".
- `tests/test_connectors.py` (parsers, fallback, endpoints) — suite 136 passed, 1 skipped.
- Data: 18 Wikimedia Commons categories harvested across 14 events → 139 accepted derivatives → gallery
  133 → 272 photos over 19 events (JFK 24 → 80); expanded JFK contact sheet (60 photos).

### Fixed
- `media_pipeline._fetch` slept for an unbounded `Retry-After` header value (a 429 could carry an
  hour) — now capped at 15 s so a harvest job cannot hang.
- Commons category-fallback entries are flagged `fallback` and penalised in smart relevance when
  they do not match the query terms.
- `MultiScoutRequest.providers` literal extended to the new provider ids.

## 2.9.0 — build 2026-12-31 (continued): jobs, contact sheets, readiness, OCR, video pipeline, peers

## 2.9.0 — build 2026-12-31 (continued): jobs, contact sheets, readiness, OCR, video pipeline, peers

### Added
- `jobs.py` — durable SQLite job queue (`jobs` table, in-process worker thread, `run_now` mode,
  running jobs re-queued on restart) + `tests/test_jobs.py`.
- `processing.py` — contact-sheet renderer (Pillow), Tesseract OCR wrapper, SRT/VTT cue parser.
- `video.py` — ffprobe summary, interval + scene-change keyframe extraction (ffmpeg `showinfo`
  timestamps), allowed-root path resolution, schema for `videos`, `video_keyframes`,
  `video_transcripts` (+ FTS5).
- `app.py` — job API (`/api/jobs`, `/api/jobs/kinds`, `/api/jobs/{id}`); contact sheets
  (`/api/contact-sheets`); OCR (`/api/ocr`); event readiness (`/api/events/{id}/readiness`);
  video (`/api/video/catalog|sources|ingest|{id}|{id}/keyframes|{id}/transcript|search`);
  peer probes (`/api/integration/peers`, `/api/integration/peers/config`).
- `build/transcribe_video.py` — host faster-whisper transcription (ffmpeg f32le decode) → SRT and
  optional POST to `/api/video/{id}/transcript`.
- `peers.json` — peer registry (Timeline 18764, Article Finder 18889, Mission Control 18888).
- Frontend: Studio → **Video & Film** page (keyframe strips, transcript, transcript search).
- `samples/videos/` (4 JFK-related clips, 38 MB) mounted read-only at `/sources`.
- Dockerfile installs `ffmpeg` and `tesseract-ocr`; copies `jobs.py processing.py video.py peers.json`.
- Docs: INSTALLATION, DATABASE, CONNECTORS, VIDEO-PIPELINE, SOCIAL-MEDIA-INTEGRATION, SPATIAL-DATA.
- Tests: `test_processing.py`, `test_jobs.py`, `test_ext_api.py`, `test_video.py` (suite 127 passed, 1 skipped).

### Fixed
- `processing.parse_subtitles` lost `end_s` on SRT lines with a leading space before the right timestamp.
- Contact sheet text is ASCII-normalised (Pillow default font lacks em-dash glyphs).
- Transcript replace deletes old FTS rows; uses `INSERT OR REPLACE` for rowid safety.
- Discovery page no longer overwrites the current workspace when its async fetch finishes after
  the user navigated away (`state.page==='discover'` guard).
- `BACKUP-DATABASE.bat` checkpoints WAL first; `RESTORE-DATABASE.bat` clears stale WAL/SHM.
- Docker build crash from C: running out of space: freed pip cache (7 GB) and build cache (20 GB).

### Data
- 4 JFK-related videos registered, 80 keyframes, 1 real transcript (10 segments).
- 3 contact sheets (jfk, uss-liberty, mlk). 1 OCR result (2,350 chars).
- 17 jobs completed in the live DB.

## 2.9.0 — build 2026-12-31 (server recovery + Image Desk + Warren corpus)
- Docker runtime restored (container `wne-visarchive`, volume `visual_archive_va-data` seeded from native DB).
- `desk.py` Image Desk, `/api/desk/*`, Studio nav regroup into workspaces, 4 tests.
- 14 Warren Commission hearing volumes ingested (`build/ingest_warren.py`), FTS5.
- Runtime .bat scripts; derivative paths migrated to relative; 10 broken derivatives removed.
- Untracked runtime DB and derivative cache; restored 42 deleted tracked files.

## 2.9.0 — 2026-12-02 (Nexus map + crawler)
- Nexus research map imported (230 / 93 / 47 / 9 / 197 rows).
- Gallery crawler with QC gate and relevance gate; 131 keyword-noise derivatives purged.
- Fixed duplicate top-level definitions that shadowed fixes.

## Earlier
See RELEASE-NOTES-v2.5..v2.9.md.
