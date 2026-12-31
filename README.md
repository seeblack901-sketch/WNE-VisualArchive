# WNE Visual Archive

The visual evidence repository and visual production environment for Who Needs Enemies (WNE).
It discovers, catalogues, indexes, preserves, examines, transforms and exports visual material
under one locally controlled application.

**Runtime:** Docker container `wne-visarchive` · port `18904` (loopback only) · FastAPI + SQLite + Pillow
**Repository:** https://github.com/seeblack901-sketch/WNE-VisualArchive
**Canonical directory:** `M:\WNE\Visual_Archive`

## Quick start

```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat        :: build + start, then http://127.0.0.1:18904
STATUS.bat              :: container status + health + /api/system/status
STOP-DOCKER.bat         :: stop (data volume preserved)
RESTART-DOCKER.bat      :: restart
BACKUP-DATABASE.bat     :: copy the live DB to .\backups\archive-<date>.sqlite3
RESTORE-DATABASE.bat backups\archive-<date>.sqlite3
UPDATE.bat              :: git pull, rebuild, restart, health check
```

Docker Compose is the authoritative runtime. Native Python remains a fallback for development only:
```
python -m uvicorn app:app --host 127.0.0.1 --port 18904
```
Do not run native and Docker against the same database file at once.

## What is in the archive (2026-12-31)

| Area | State |
|---|---|
| Events (dossiers) | 67, each with 6 collection segments |
| Nexus research map | 230 event leads · 93 people/entities · 47 relationships · 9 sourced claims · 197 tracker rows (1880–2023) |
| Curated galleries | 16 events with photographs (curated local picks + QC-gated crawled derivatives) |
| Image Desk | 15 adjustment operations, 8 historical presets, derivative records with recipes |
| Text corpus | 60 articles (incl. 14 Warren Commission hearings volumes, public domain), 53 quotes, 2 claims, FTS5 |
| Case records | 31, with a status vocabulary that separates documented findings from allegations |
| Sources | 66-entry link registry with health classes and a retired ledger |
| Tests | 105 passed, 1 skipped |

## Workspaces

- **Explore** — Discovery (live catalogue search), Archive Gallery, Atlas, Nexus
- **Collections** — Event Workspace, All Events
- **Evidence** — Authenticity, Review Queue, Archive Map, Sources
- **Studio** — Image Desk, Import Media, Local Index
- **Geography** — Spatial / VR
- **System** — Health & Docs

## Documentation

| Document | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, data model, file layout, design decisions |
| [STATUS.md](STATUS.md) | What is built and tested, partial, blocked, or not started |
| [IMAGE-DESK.md](IMAGE-DESK.md) | The treatment studio: operations, presets, API, guarantees |
| [RIGHTS-AND-AUTHENTICITY.md](RIGHTS-AND-AUTHENTICITY.md) | Rights classes, authenticity lanes, derivative rules |
| [DOCKER.md](DOCKER.md) | Container runtime, volume, backup/restore, rebuilding |
| [API.md](API.md) | Endpoint map |
| [MISSION-CONTROL-HANDOFF.md](MISSION-CONTROL-HANDOFF.md) | Service contract for WNE Mission Control |
| [NEEDS.md](NEEDS.md) | What other WNE services provide, what this needs |
| [DEVELOPMENT-ROADMAP.md](DEVELOPMENT-ROADMAP.md) | Roadmap and phase status |
| [CHANGELOG.md](CHANGELOG.md) | Changes by build |
| [ARCHIVE-LOCATIONS.md](ARCHIVE-LOCATIONS.md) | Where every WNE archive lives on disk |

## Evidence discipline (non-negotiable)

- Originals are never modified. The Image Desk writes new derivatives and hashes the source before and after.
- Rights and authenticity are separate fields. Unknown rights are never treated as public domain.
- A treatment is labelled as a modern derivative, not the original; a reconstruction is never a historical photograph.
- Discovery never downloads originals. Acquisition is approval-based.
- Status vocabulary (Confirmed / Partly confirmed / Alleged-disputed) keeps documented findings separate from allegations.

## Layout

```
M:\WNE\Visual_Archive\
  app.py                 FastAPI app — REST API, SQLite, search, discovery, gallery, nexus, desk routes
  media_pipeline.py      Phase 1 media pipeline (catalogue thumbnails → derivatives, QC, hashes)
  desk.py                Image Desk — image treatments that never modify sources
  qc_agent.py, provenance_audit.py
  static/index.html      single-file UI (workspaces, gallery, nexus, Image Desk)
  data/                  archive.sqlite3, derivatives/, display_variants/  (runtime data — not in git)
  build/                 reproducible ingestion scripts (crawler, seeds, Warren ingest, segments)
  tests/                 105 pytest tests
  ops/                   watchdog, handoff notes, execution plan
  *.bat                  start/stop/status/backup/restore/update
```
