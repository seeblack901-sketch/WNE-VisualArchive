# Architecture

## Shape

A single local FastAPI process (port 18904) serving a single-file UI and a SQLite database.
Exportable, offline, no external services. The application is one `app.py` plus focused modules,
kept stable by 127 tests.

```
Browser (static/index.html)
        |  fetch /api/...
        v
FastAPI app.py  ────────────►  SQLite data/archive.sqlite3  (WAL, FTS5)
   │  ├── media_pipeline.py  (crawled derivatives, QC, perceptual hashes)
   │  ├── desk.py            (Image Desk: source → recipe → derivative)
   │  ├── processing.py      (contact sheets, OCR wrapper, subtitle parser)
   │  ├── video.py           (ffprobe summary, keyframes, scene detection)
   │  ├── jobs.py            (jobs table + worker thread)
   │  └── qc_agent.py / provenance_audit.py
   ├── static/gallery/img   + data/derivatives (image caches)
   ├── data/display_variants (Image Desk output), data/contact_sheets, data/video (keyframes)
   └── peers.json → /api/integration/peers (read-only probes of Timeline, Article Finder, …)
```

## Data model (core tables)

| Group | Tables |
|---|---|
| Investigations | `events` (67), `collection_memberships`, `scout_runs`, `camera_pairs`, `spatial_leads`, `assets`, `candidates`, `audit` |
| Nexus research map | `nexus_events` (230), `nexus_nodes` (93), `nexus_edges` (47), `nexus_claims` (9), `nexus_tracker` (197) |
| Case records | `case_records` (31) |
| Text corpus | `articles` (60), `quotes` (53), `claims` (2), `claim_sources`, + FTS5 `articles_fts`, `quotes_fts`, `claims_fts` |
| Media derivatives | `media_derivatives`, `media_derivative_files`, `visual_hash_cache`, `thumbnail_cache` |
| Image Desk | `image_desk` |
| Jobs | `jobs` |
| Contact sheets / OCR | `contact_sheets`, `ocr_results` |
| Video | `videos`, `video_keyframes`, `video_transcripts`, FTS5 `video_transcripts_fts` |

## Processing jobs

`jobs.py` provides a durable queue: `enqueue`, `claim_next` (atomic `BEGIN IMMEDIATE`),
`run_job` (records result or failure + traceback tail), `recover_running` (re-queue on boot),
`start_worker` (daemon thread polling every 1.5 s; started by FastAPI `startup`, stopped on
`shutdown`, disabled with `WNE_DISABLE_JOB_WORKER=1`). Handlers registered in `app.py`:
`contact_sheet`, `ocr`, `video_probe`, `video_keyframes`. Short jobs can run inline via `run_now=1`.
There is no cancel endpoint yet; the worker is single-threaded and in-process.

## Video pipeline

`video.py` handles allowed-root path checks, ffprobe, and ffmpeg extraction (interval frames with
`fps=1/N`; scene frames with `select='gt(scene,TH)'` + `showinfo` for `pts_time`). Outputs live in
`data/video/<video_id>/`. Transcripts are ingested as timed segments (or SRT/VTT) into
`video_transcripts` + FTS5. See `VIDEO-PIPELINE.md`.

## Storage & lifecycle

- **Docker volume** `visual_archive_va-data` → `/app/data`. SQLite WAL needs POSIX shared memory,
  which a Windows bind mount cannot provide.
- **Read-only bind** `./samples/videos` → `/sources` for the video pipeline.
- **Static** assets (UI, curated gallery picks) ship in the image.
- **Seed on first boot**: `nexus_seed.json` recreates the Nexus map and case records in an empty DB.
- **Native data folder** is kept in step from the Docker volume after changes.

## Image surfaces

1. **Local curated picks** (`static/gallery/local_picks.json`) — hand-picked originals.
2. **Crawled derivatives** (`data/derivatives/<id>/{320,640,1280}.webp`) — relevance-gated crawler,
   QC gate, perceptual duplicate collapse.
3. **Image Desk derivatives** (`data/display_variants/<id>.jpg`) — labelled treatments, never evidence.
4. **Contact sheets** (`data/contact_sheets/<event>-<id>.jpg`) — rendered from 1 + 2.
5. **Video keyframes** (`data/video/<video_id>/*.jpg`).

## Text search

FTS5 tables: `articles_fts(title,text,author)`, `quotes_fts(text,speaker)`,
`claims_fts(statement)` are standalone — ingestion inserts FTS rows explicitly.
`video_transcripts_fts(text,speaker)` shares rowids with `video_transcripts`.
`phrase_timeline` groups phrase matches by article year.

## Known structural limits

- `app.py` is a monolith (~4,000 lines); route modules are not extracted yet.
- No migration framework; schema additions are `CREATE TABLE IF NOT EXISTS` at import.
- Worker is in-process (one worker); no job cancel; long jobs block the queue loop.
- Transcription runs on the host (faster-whisper), not in the container.
