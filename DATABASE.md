# Database

**Engine:** SQLite 3 (WAL; falls back to a rollback journal when POSIX shared memory is unavailable)
**Live file:** Docker volume `visual_archive_va-data` → `/app/data/archive.sqlite3`
**Native copy:** `M:\WNE\Visual_Archive\data\archive.sqlite3` (kept in step from Docker)
**Size:** ~61.5 MB (mostly the 14 Warren Commission hearing volumes, ~26 MB of text)

Schema is created idempotently at import time: `init()` in `app.py` plus `ensure_schema(DB)`
in `media_pipeline.py`, `desk.py`, `jobs.py`, `video.py`. New tables are added with
`CREATE TABLE IF NOT EXISTS`; there is no migration framework yet (additive changes only).

## Table map (live counts, 2026-12-31)

| Group | Tables | Live rows |
|---|---|---|
| Investigations | `events`, `sources` | 67 events, 20 base sources (link registry has 66 entries) |
| Assets & review | `assets`, `candidates`, `audit`, `local_index`, `collection_memberships` | 4 assets, 7 candidates, 3 memberships |
| Text corpus | `articles`, `quotes`, `claims`, `claim_sources` + FTS5 `articles_fts`, `quotes_fts`, `claims_fts` | 60 articles, 53 quotes, 2 claims |
| Nexus research map | `nexus_events`, `nexus_nodes`, `nexus_edges`, `nexus_claims`, `nexus_tracker` | 230 / 93 / 47 / 9 / 197 |
| Case records | `case_records` | 31 |
| Media derivatives | `media_derivatives`, `media_derivative_files`, `visual_hash_cache`, `thumbnail_cache` | 122 usable derivatives, 338-file index minus removed rows |
| Image Desk | `image_desk` | 0 persisted (preview derivatives are derived on demand) |
| Jobs | `jobs` | 17 done (contact sheets, OCR, video probe, keyframes) |
| Contact sheets | `contact_sheets` | 3 (jfk 24, uss-liberty 6, mlk 14) |
| OCR | `ocr_results` | 1 (Warren Commission Exhibit 2580, 2,350 chars) |
| Video | `videos`, `video_keyframes`, `video_transcripts` + FTS5 `video_transcripts_fts` | 4 videos, 80 keyframes, 10 transcript segments |
| Spatial | `spatial_leads`, `camera_pairs`, `scout_runs` | 0 leads, 21 scout runs |

### Key columns

- `events(id, name, year, category)` — 67 dossiers.
- `articles(id, event_id, source_url, canonical_url, title, author, publication, published_at,
  language, translation_status, text, text_hash UNIQUE, wayback_url, recovered, extracted_at,
  rights_status, authenticity_lane)`.
- `claims(id, event_id, statement, status, origin_ref, confidence, first_use_year, last_use_year)`.
- `case_records(id, event_id, name, years, y0, y1, actors, what_happened, israel_connection,
  status, source, source_url, note, created_at)`.
- `media_derivatives(id, collection, record_id, provider, title, source_url, origin_url,
  media_type, rights, license, status, width, height, sharpness, qc_state, qc_reasons, phash,
  dhash, …)`; `media_derivative_files(derivative_id, width, format, path, bytes)` —
  `path` is relative to `data/` (`derivatives/<id>/<width>.<fmt>`).
- `image_desk(id, source_kind, source_id, source_path, source_sha256, treatment, recipe JSON,
  label, category, rights, authenticity_lane, output_path, output_sha256, width, height,
  source_unchanged, note, created_at)`.
- `jobs(id, kind, status, payload, result, error, progress, attempts, created_at, started_at,
  finished_at)` — statuses `queued | running | done | failed`; running jobs are re-queued on startup.
- `videos(id, event_id, title, source_path UNIQUE, source_sha256, bytes, duration_s, width,
  height, fps, video_codec, audio_codec, probe_json, rights, authenticity_lane, status,
  created_at, updated_at)`.
- `video_keyframes(id, video_id, timestamp_s, kind, path, width, height, sha256, scene_score,
  created_at)` — `path` relative to `data/video/`.
- `video_transcripts(id, video_id, start_s, end_s, text, speaker, source, created_at)`.
- `contact_sheets(id, event_id, title, path, count, width, height, items_json, created_at)`.
- `ocr_results(id, source_path, source_sha256, engine, lang, text, chars, created_at)` —
  unique on (source_path, source_sha256).

## Full-text search

- `articles_fts(title, text, author)`, `quotes_fts(text, speaker)`, `claims_fts(statement)` are
  standalone FTS5 tables. Ingestion must insert the FTS row explicitly (see `build/ingest_warren.py`,
  the `/api/text/ingest` route and `/api/text/claims`).
- `video_transcripts_fts(text, speaker)` is keyed by the rowid of `video_transcripts`.
  Replacing a transcript deletes the old FTS rows first; inserts use `INSERT OR REPLACE`.
- `phrase_timeline` queries FTS phrase matches and groups by the article's `published_at` year.

## Backup and restore (tested 2026-12-31)

```cmd
BACKUP-DATABASE.bat    :: docker exec ... PRAGMA wal_checkpoint(TRUNCATE) then docker cp to backups\
RESTORE-DATABASE.bat backups\archive-<date>.sqlite3
```

Restore stops the container, copies the file to `/app/data/archive.sqlite3.restore`, starts the
container, replaces the DB (deleting `-wal`/`-shm`), restarts and the app re-opens the DB.
Verified: after restoring `backups\archive-20261231-000347.sqlite3` → health ok, 4 videos,
60 articles, video search still returns its 2 hits.

## Integrity notes

- Source images are hashed (SHA-256) before and after Image Desk operations; the source file is
  never written to (see `IMAGE-DESK.md`).
- Video `source_sha256` is stored for every registered video; keyframe files are hashed too.
- `data/archive.sqlite3.pre_pathfix` is the pre-migration copy made when derivative paths were
  rewritten from absolute Windows paths to relative paths.
