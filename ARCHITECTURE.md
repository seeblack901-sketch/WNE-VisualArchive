# Architecture

## Shape

A single local FastAPI process (port 18904) serving a single-file UI and a SQLite database.
That is a deliberate choice: the archive must be usable offline, be copyable, and have no
external services. The directive's suggested `app/` package split is a future refactor; today the
application is one `app.py` plus focused modules, kept stable by 105 tests.

```
Browser (static/index.html, 125 KB single file)
        |  fetch /api/...  (same origin)
        v
FastAPI app.py  ────────────►  SQLite data/archive.sqlite3  (WAL, FTS5)
   │  ├── media_pipeline.py  (catalog thumbnails → derivatives, QC, perceptual hashes)
   │  ├── desk.py            (Image Desk: source → recipe → derivative)
   │  └── qc_agent.py / provenance_audit.py
   └── static/gallery/img  + data/derivatives (derivative image caches)
```

## Data model (core tables)

| Group | Tables |
|---|---|
| Investigations | `events` (67), `collection_memberships`, `scout_runs`, `camera_pairs`, `spatial_leads`, `assets`, `candidates`, `audit` |
| Nexus research map | `nexus_events` (230), `nexus_nodes` (93), `nexus_edges` (47), `nexus_claims` (9), `nexus_tracker` (197) |
| Case records | `case_records` (31) |
| Text corpus | `articles` (60), `quotes` (53), `claims` (2), `claim_sources`, + FTS5: `articles_fts`, `quotes_fts`, `claims_fts` |
| Media derivatives | `media_derivatives` (132), `media_derivative_files` (338), `visual_hash_cache`, `thumbnail_cache` |
| Image Desk | `image_desk` (source hash, recipe JSON, output hash, label, category, rights, authenticity lane) |

`articles` includes 14 full Warren Commission hearing volumes (public domain, ~26 MB text) plus
46 previously ingested Wikipedia/OpenAlex/GDELT/IA records.

## Storage & lifecycle

- **Docker volume** `visual_archive_va-data` → `/app/data`. SQLite needs POSIX shared memory for WAL,
  which a Windows bind mount cannot provide; the database lives in a named volume instead.
- **Static** assets (UI, local gallery picks) ship in the image. Gallery derivative caches
  (`data/derivatives`), crawled derivative thumbs, and Image Desk outputs (`data/display_variants`)
  live in the volume.
- **Seed on first boot**: `nexus_seed.json` recreates the Nexus map and case records in an empty DB.
- **Seed from native**: to copy the full corpus into a fresh volume, use the command in DOCKER.md.

## Image surfaces

1. **Local curated picks** (`static/gallery/local_picks.json`) — hand-picked official originals
   (USS Liberty US Navy photos, JFK records, MLK surveillance files, etc.); `dims_note` says "original scan dimensions".
2. **Crawled derivatives** (`data/derivatives/<id>/{320,640,1280}.webp`) — produced by the
   relevance-gated crawler using `media_pipeline.py`: QC gate (edge ≥ 400, ≥ 0.18 MP, aspect 0.25–4.0,
   ≤ 400 KB, sharpness ≥ 8), perceptual duplicate collapse (Hamming ≤ 6), thumbnail-only fetching.
3. **Image Desk derivatives** (`data/display_variants/<id>.jpg`) — treatments of sources 1 or 2.

The gallery merges 1 + 2 (QC pass/warn only), de-duplicated by hash. The gallery does not expose
the Image Desk outputs as evidence photographs; they are separate, labelled derivatives.

## Text search

SQLite FTS5 virtual tables mirror `articles` (title/text/author), `quotes` (text/speaker), and
`claims` (statement). Standalone FTS means ingestion must insert the FTS row explicitly
(`build/ingest_warren.py` does this). `phrase_timeline` queries FTS5 phrase matches and groups
by the article's `published_at` year.

## Crawler

`build/crawl_gallery.py` uses the running app's `/api/discover` for candidates, requires a title
match against per-event subject vocabulary (`build/crawl_seeds.json`), then runs
`media_pipeline.DerivativePipeline.process()` at 1280px. Re-runnable: derivative ids are keyed by
(collection, record_id, origin_url).

## Known structural limits

- `app.py` is a monolith (~3,250 lines); route modules and a proper jobs queue are not yet extracted.
- No background job scheduler is running; ingestion is script-driven.
- No OCR, no video processing, no transcript pipeline yet.
- The website recorder for "under the hood" is SQLite triggers/audit table `audit` only.
