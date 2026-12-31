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
| Manifest | `GET /api/manifest/download` |
| API docs | OpenAPI at `/docs` (FastAPI built-in) and `api.md` |

## Paths

| What | Where |
|---|---|
| Canonical application directory | `M:\WNE\Visual_Archive` |
| Database | volume `visual_archive_va-data` → `/app/data/archive.sqlite3`; native copy `M:\WNE\Visual_Archive\data\archive.sqlite3` |
| Derivatives (crawled) | volume `/app/data/derivatives` |
| Image Desk outputs | volume `/app/data/display_variants` |
| Static UI + curated gallery | baked into the image from `static/` |
| Repository | https://github.com/seeblack901-sketch/WNE-VisualArchive (branch `master`) |
| Backups | `BACKUP-DATABASE.bat` → `M:\WNE\Visual_Archive\backups\` |

## What Visual Archive provides

- `GET /api/events` — 67 dossiers with 6 segments each (`/api/events/{id}/segments`)
- `GET /api/atlas` — investigation atlas (8 groups, research leads)
- `GET /api/dossiers/{id}`, `/api/export/dossier/{id}`, `/api/export/story-engine/{id}`, `/api/export/timeline/{id}`
- `GET /api/gallery/events`, `/api/gallery/{event_id}`, `/api/gallery/search` — curated, QC-gated galleries
- `GET /api/nexus/summary|events|graph|claims|tracker` — 230-event research map
- `GET /api/case-records` — 31 structured case records (status labels)
- `POST /api/leads/inbound` (Social Media Hunter / X Hunter / Montage Hunter / Scout Director) + `GET /api/leads/routing`
- `GET /api/text/search`, `GET /api/text/stats`, `POST /api/text/ingest`, `POST /api/text/claims`, `GET /api/phrase-timeline`
- `GET /api/desk/catalog`, `POST /api/desk/derive`, `GET /api/desk/derivatives` — Image Desk
- `GET /api/discover` (LOC / Commons / Internet Archive), `GET /api/wayback/recover`, `GET /api/link-registry`
- `GET /api/assets`, `POST /api/assets/upload`, `GET /api/events/{id}/collections`, `GET /api/spatial/*`

## What Visual Archive needs

| From | Need | Status |
|---|---|---|
| Mission Control | Register `visual-archive`; poll `/api/integration/ping` | open |
| Social Media Hunter | Implement `contracts/lead-ingestion-v1` → POST `/api/leads/inbound` | contract exists, hunter not built |
| Article Finder / Discovery | Share article images/docs; use the same `articles` schema | open |
| Story Engine | Consume `/api/export/story-engine/{id}` | open |
| Timeline Engine | Consume `/api/export/timeline/{id}` | open |
| Relationship Nexus | Accept `nexus_nodes` / `nexus_edges` export | open |
| Montage Hunter | Video assets/keyframes feed | not started |
| Mission Control | Approve or defer LAN exposure (`0.0.0.0` + `X-WNE-Key`) | open |

## Security posture

- Loopback only. No public exposure. LAN requires explicit approval plus `X-WNE-Key` (not enforced yet).
- Non-root container user (uid 10001). No secrets in source control.
- No automatic original downloads. Discovery metadata-only.
- TLS verification always on for outbound calls (`WNE_CA_BUNDLE` for an intercepting proxy).

## Restart / backup / recovery

```
START-DOCKER.bat / STOP-DOCKER.bat / RESTART-DOCKER.bat / STATUS.bat
BACKUP-DATABASE.bat → backups/archive-<date>.sqlite3
RESTORE-DATABASE.bat backups/archive-<date>.sqlite3
```
If the container is lost: `docker compose up -d --build` reboots from the volume; seeding the
volume from the native DB is documented in DOCKER.md.

## Current limitations (honest)

- No video processing yet (keyframes, scenes, transcripts).
- No OCR.
- No background job runner/scheduler; ingestion is script-driven.
- The 230-event Nexus tracker shows almost no records located yet — that is the real work queue.
- 16 of 67 archived events have galleries.
- LAN auth not enforced.
- Image Desk has no layers/compositing/subject masking.
