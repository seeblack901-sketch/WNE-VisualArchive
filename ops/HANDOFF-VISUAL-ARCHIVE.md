# Visual Archive — handoff (2026-12-31)

## What was done

- Server brought back in Docker (`wne-visarchive:2.9.0`, volume `visual_archive_va-data`), seeded
  from the native DB (16 galleries, 31 case records, 230 nexus events, 60 articles incl. Warren
  Commission hearings).
- Restored 42 tracked files deleted from the working tree; unindexed 302 stale derivative blobs.
- Built the Image Desk (desk.py + Studio UI + 4 tests).
- Ingested 14 Warren Commission hearing volumes (public domain, ~26 MB) via Gutenberg/Internet Archive.
- Regrouped navigation into Explore / Collections / Evidence / Studio / Geography / System.
- Docs written; see README, ARCHITECTURE, STATUS, IMAGE-DESK, MISSION-CONTROL-HANDOFF.

## What remains

- Video, OCR, jobs scheduler, Social Media Hunter, story/timeline adapters.
- `N:\vis` media archive is unavailable (drive not mounted). Storage is very tight
  (M: 0.4 GB, C: 18 GB, J: 23 GB free).
- `.venv` is broken; native dev uses system Python 3.12.
