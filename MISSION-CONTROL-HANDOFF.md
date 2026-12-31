# Communication Contract — Visual Archive → Mission Control

**FROM:** WNE Visual Archive (`wne-visual-archive`)
**TO:** WNE Mission Control
**DATE:** 2026-12-31
**SUBJECT:** Service identity, runtime, capabilities, integration needs and development handoff

## Service identity

| Field | Value |
|---|---|
| App ID | `wne-visual-archive` |
| Name | Visual Archive |
| Version | 2.9.0 (build 2026-12-31) |
| Runtime | Docker container `wne-visarchive` (Compose project `visual_archive`) |
| Port | 18904, bound to 127.0.0.1 only |
| Base URL | http://127.0.0.1:18904 |
| Health | `GET /health` → `{"status":"ok","app_id":"wne-visual-archive","version":"2.9.0"}` |
| Capabilities | `GET /capabilities` |
| Integration ping | `GET /api/integration/ping` |
| Peer probes | `GET /api/integration/peers` |
| Manifest | `GET /api/manifest/download` · `/api/integration/manifest` |
| API docs | OpenAPI at `/docs` and `API.md` |

## Paths

| What | Where |
|---|---|
| Canonical application directory | `M:\WNE\Visual_Archive` |
| Database | volume `visual_archive_va-data` → `/app/data/archive.sqlite3`; native copy `M:\WNE\Visual_Archive\data\archive.sqlite3` |
| Derivatives (crawled) | volume `/app/data/derivatives` |
| Image Desk outputs | volume `/app/data/display_variants` |
| Contact sheets | volume `/app/data/contact_sheets` |
| Video keyframes/transcripts | volume `/app/data/video` + DB |
| Video sources (read-only) | `M:\WNE\Visual_Archive\samples\videos` → `/sources` |
| Repository | https://github.com/seeblack901-sketch/WNE-VisualArchive (branch `master`) |
| Backups | `M:\WNE\Visual_Archive\backups\` |
| Coordination package | `10-PROJECTS\SyncRepo\services\visual-archive\` (Default Project) |
| Shared handoff | `WNE_INTELLIGENCE_CORE\09_SHARED_WORKSPACE\HANDOFFS\WNE-H-00002_visual-archive-2026-12-31.md` |

## What Visual Archive provides

- `GET /api/events` — 67 dossiers with 6 segments each (`/api/events/{id}/segments`)
- `GET /api/events/{id}/readiness` — readiness report (11 dimensions, level, gaps)
- `GET /api/atlas`, `/api/dossiers/{id}`, `/api/export/{dossier|story-engine|timeline}/{id}`
- `GET /api/gallery/events`, `/api/gallery/{event_id}`, `/api/gallery/search`
- `GET /api/nexus/summary|events|graph|claims|tracker` — 230-event research map
- `GET /api/case-records` — 31 structured case records
- `POST /api/leads/inbound` + `GET /api/leads/routing` (hunter lead contract)
- `GET /api/text/search`, `/api/text/stats`, `POST /api/text/ingest`, `POST /api/text/claims`, `GET /api/phrase-timeline`
- `GET /api/desk/catalog`, `POST /api/desk/derive`, `GET /api/desk/derivatives`
- `GET /api/contact-sheets`, `POST /api/contact-sheets`
- `POST /api/ocr`, `GET /api/ocr`
- `GET /api/video/catalog|sources|search`, `POST /api/video/ingest`, `/api/video/{id}/keyframes|transcript`
- `GET /api/jobs`, `/api/jobs/kinds`, `POST /api/jobs`, `GET /api/jobs/{id}`
- `GET /api/discover` (9 live providers: loc, locpictures, commons, openverse, flickr, internetarchive, smithsonian, aic, cleveland), `GET /api/discover/providers`, `GET /api/wayback/recover`, `GET /api/link-registry`, `GET /api/providers/health`
- `GET /api/commons/categories`, `GET /api/commons/category`, `POST /api/commons/harvest` (Wikimedia Commons category harvest into gated gallery derivatives)
- `GET /api/integration/peers` — live status of Timeline (reachable 2.3), Article Finder (reachable 2.0), Mission Control (unreachable 2026-12-31)

## What Visual Archive needs

| From | Need | Status |
|---|---|---|
| Mission Control | Register `visual-archive`; poll `/health`; approve/defer LAN | open — peer not running at last probe |
| Social Media Hunter | POST leads to `/api/leads/inbound` (contract in `SOCIAL-MEDIA-INTEGRATION.md`) | contract tested; hunter not built |
| Article Finder | Share extracted images/text; agree image-to-article association (API currently read-only) | peer reachable; no data exchange yet |
| Timeline Engine | Consume `/api/export/timeline/{id}` or supply dated events for photo dates | peer reachable; no data exchange yet |
| Story Engine | Consume `/api/export/story-engine/{id}` | open |
| Relationship Nexus | Accept `nexus_nodes` / `nexus_edges` export | open |
| Montage Hunter | Video clips/keyframes exchange | not started |
| Operator | Storage for originals; decide LAN exposure; start Mission Control | open |

## Security posture

- Loopback only. LAN requires explicit approval plus `X-WNE-Key` (not enforced yet).
- Non-root container user (uid 10001). No secrets in source control.
- Discovery metadata-only; no automatic original downloads.
- Video sources mounted read-only; originals never written.
- TLS verification stays on for outbound calls (`WNE_CA_BUNDLE` to pin a CA).

## Restart / backup / recovery

```
START-DOCKER.bat / STOP-DOCKER.bat / RESTART-DOCKER.bat / STATUS.bat
BACKUP-DATABASE.bat → backups/archive-<date>.sqlite3   (tested; restores verified)
RESTORE-DATABASE.bat backups/archive-<date>.sqlite3
```
If the container is lost: `docker compose up -d --build` reboots from the volume.

## Current limitations (honest)

- Video transcription is a host script (faster-whisper); not in the container image.
- No video upload endpoint (files via `samples/videos` or `data/videos`).
- No layers/compositing/masks in the Image Desk.
- No GIS ingestion or uncertainty-aware map rendering yet.
- Social hunters do not exist as services yet.
- Peers are probed (health/capabilities) but no peer exchange test has been performed.
- 16 of 67 events have galleries; JFK is the deepest slice (24 photos, 60 articles, 4 videos, 1 contact sheet, 1 OCR result).
- `app.py` monolith; job worker single-threaded in-process.
