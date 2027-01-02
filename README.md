# WNE Visual Archive

The visual evidence repository and visual production environment for Who Needs Enemies (WNE).
It discovers, catalogues, indexes, preserves, examines, transforms and exports visual material
under one locally controlled application.

**Runtime:** Docker container `wne-visarchive` · port `18904` (loopback only) · FastAPI + SQLite + Pillow + ffmpeg + Tesseract
**Repository:** https://github.com/seeblack901-sketch/WNE-VisualArchive
**Canonical directory:** `M:\WNE\Visual_Archive`

## Quick start

```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat        :: build + start, then http://127.0.0.1:18904
STATUS.bat              :: container status + health + /api/system/status
STOP-DOCKER.bat         :: stop (data volume preserved)
RESTART-DOCKER.bat      :: restart
BACKUP-DATABASE.bat     :: checkpoint WAL + copy the live DB to .\backups\archive-<date>.sqlite3
RESTORE-DATABASE.bat backups\archive-<date>.sqlite3
UPDATE.bat              :: git pull, rebuild, restart, health check
```

## What is in the archive (2026-12-31)

| Area | State |
|---|---|
| Events (dossiers) | 67, each with 6 collection segments |
| Nexus research map | 230 event leads · 93 people/entities · 47 relationships · 9 sourced claims · 197 tracker rows (1880–2023) |
| Curated galleries | 17 events · 140 curated photographs (local picks + QC-gated crawled derivatives + curated Wikimedia Commons harvest) · JFK 25 |
| Image Desk | 15 operations · 8 presets · labelled derivatives with recipes and source/output SHA-256 |
| Contact sheets | 4 rendered (JFK 24, JFK expanded 60, USS Liberty 6, MLK 14) |
| Video & Film | 4 JFK-related clips · 80 ffmpeg keyframes · 1 real 10-segment transcript, searchable with timestamps |
| OCR | Tesseract in the container; 2,350 chars extracted from Warren Commission Exhibit 2580 |
| Text corpus | 60 articles (incl. 14 Warren Commission hearings volumes, public domain, ~26 MB) · 53 quotes · 2 claims · FTS5 |
| Case records | 31, with a status vocabulary that separates documented findings from allegations |
| Jobs | durable queue + worker thread (`contact_sheet`, `ocr`, `video_probe`, `video_keyframes`, `commons_harvest`) · 37 done |
| Sources | 68-entry link registry · 9 live discovery adapters: LOC, LOC Prints & Photographs, Wikimedia Commons (search + curated-category fallback), Openverse, Flickr feed, Internet Archive, Smithsonian Open Access, AIC, Cleveland · Commons category harvest |
| Peers | Timeline Engine 2.3 and Article Finder 2.0 reachable via `/api/integration/peers`; Mission Control offline |
| Tests | 142 passed, 1 skipped |

## Workspaces

- **Explore** — Discovery (live catalogue search), Archive Gallery, Atlas, Nexus
- **Collections** — Event Workspace, All Events
- **Evidence** — Authenticity, Review Queue, Archive Map, Sources
- **Studio** — Image Desk, Video & Film, Import Media, Local Index
- **Geography** — Spatial / VR
- **System** — Health & Docs

## Documentation

| Document | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, data model, file layout, design decisions |
| [STATUS.md](STATUS.md) | Living status: built and tested, partial, blocked, not started |
| [INSTALLATION.md](INSTALLATION.md) | Prerequisites, run scripts, native dev, troubleshooting |
| [DOCKER.md](DOCKER.md) | Container runtime, volume, seeding, backup/restore, rebuilding |
| [DATABASE.md](DATABASE.md) | Tables, FTS, backups, integrity notes |
| [API.md](API.md) | Endpoint map |
| [CITE.md](CITE.md) | WNE Cite — citation objects, formats, cite-check, Evidence Pack |
| [CONNECTORS.md](CONNECTORS.md) | Discovery adapters, crawler, text connectors, peers, exports |
| [IMAGE-DESK.md](IMAGE-DESK.md) | Treatment studio: operations, presets, API, guarantees |
| [VIDEO-PIPELINE.md](VIDEO-PIPELINE.md) | Video probe, keyframes, transcripts, search, transcription script |
| [SOCIAL-MEDIA-INTEGRATION.md](SOCIAL-MEDIA-INTEGRATION.md) | Inbound lead contract and dedupe rules |
| [SPATIAL-DATA.md](SPATIAL-DATA.md) | Spatial tables, routes, discipline, gaps |
| [RIGHTS-AND-AUTHENTICITY.md](RIGHTS-AND-AUTHENTICITY.md) | Rights classes, authenticity lanes, derivative rules |
| [MISSION-CONTROL-HANDOFF.md](MISSION-CONTROL-HANDOFF.md) | Service contract for WNE Mission Control |
| [NEEDS.md](NEEDS.md) | What other WNE services provide, what this needs |
| [DEVELOPMENT-ROADMAP.md](DEVELOPMENT-ROADMAP.md) | Roadmap and phase status |
| [CHANGELOG.md](CHANGELOG.md) | Changes by build |
| [ARCHIVE-LOCATIONS.md](ARCHIVE-LOCATIONS.md) | Where every WNE archive lives on disk |

## Evidence discipline (non-negotiable)

- Originals are never modified. The Image Desk writes new derivatives and hashes the source before and after; video sources are read-only.
- Rights and authenticity are separate fields. Unknown rights are never treated as public domain.
- A treatment is labelled as a modern derivative, not the original; a reconstruction is never a historical photograph.
- Discovery never downloads originals. Acquisition is approval-based.
- Status vocabulary (Confirmed / Partly confirmed / Alleged-disputed) keeps documented findings separate from allegations.
- Readiness levels describe what this archive holds — they are not a claim of completeness.

## Layout

```
M:\WNE\Visual_Archive\
  app.py                 FastAPI app — REST API, SQLite, search, discovery, gallery, nexus, desk, jobs, video, peers
  media_pipeline.py      media derivative pipeline (QC, perceptual hashes, WebP derivatives)
  desk.py                Image Desk — image treatments that never modify sources
  processing.py          contact sheets, OCR wrapper, subtitle parsing
  video.py               ffprobe summary, keyframe/scene extraction, transcript schema
  jobs.py                durable processing-job queue + worker thread
  peers.json             WNE peer registry for /api/integration/peers
  qc_agent.py, provenance_audit.py
  static/index.html      single-file UI (workspaces, gallery, nexus, Image Desk, Video & Film)
  data/                  runtime data — not in git (archive.sqlite3, derivatives/, contact_sheets/, video/, …)
  backups/               DB backups from BACKUP-DATABASE.bat (not in git)
  samples/videos/        read-only video sources mounted at /sources in Docker
  build/                 reproducible ingestion scripts (crawler, Warren ingest, transcribe, segments, …)
  tests/                 127 tests
  ops/                   watchdog, handoff notes
  *.bat                  start/stop/restart/status/backup/restore/update
```
