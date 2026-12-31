# API map

Base: `http://127.0.0.1:18904` (loopback). OpenAPI: `/docs`.

## System
- `GET /health` · `GET /capabilities` · `GET /api/system/status` · `GET /api/integration/ping` · `GET /api/manifest/download` · `GET /api/integration/manifest`

## Archive & discovery
- `GET /api/events` · `GET /api/events/{id}/segments` · `GET /api/events/{id}/sources` · `GET /api/events/{id}/research-plan`
- `GET /api/atlas` · `GET /api/featured` · `GET /api/featured/{id}` · `GET /api/dossiers/{id}`
- `GET /api/incidents` · `GET /api/archive-map` · `GET /api/sources` · `GET /api/link-registry` · `GET /api/providers/health`
- `GET /api/discover` · `POST /api/discover/save` · `GET /api/discover/providers`
- `GET /api/search` · `GET /api/wayback/recover`
- `GET /api/events/{id}/collections` · `POST /api/collections/assign` · `GET /api/events/{id}/collections/{cid}/records`
- `POST /api/collections/scout` (+ `/save`, `/multi`, `/smart`)
- `GET /api/events/{id}/triage` · `POST /api/events/triage/assign`
- `GET /api/events/{id}/collections/coverage` · `GET /api/events/{id}/collections/manifest`
- `GET /api/export/story-engine/{id}` · `/api/export/timeline/{id}` · `/api/export/dossier/{id}`

## Gallery / Nexus / Cases / Leads (v3.1)
- `GET /api/gallery/events` · `GET /api/gallery/{event_id}` · `GET /api/gallery/search`
- `GET /api/nexus/summary` · `/api/nexus/events` · `/api/nexus/graph` · `/api/nexus/claims` · `/api/nexus/tracker`
- `GET /api/case-records` · `GET /api/case-records/{id}`
- `GET /api/leads/routing` · `POST /api/leads/inbound`

## Text layer
- `GET /api/text/search?q=&type=` · `GET /api/text/stats` · `POST /api/text/ingest` · `POST /api/text/claims` · `GET /api/phrase-timeline`

## Media, assets, spatial
- `GET /api/assets` · `POST /api/assets/upload` · `GET /api/assets/{id}` · `PATCH /api/assets/{id}` · `GET /api/assets/{id}/download` · `GET /api/assets/{id}/obsidian`
- `GET /api/stats` · `GET /api/authenticity` · `PATCH /api/authenticity/{collection}/{record_id}`
- `GET /api/candidates` · `POST /api/candidates` · `POST /api/candidates/decision` · `GET /api/candidates/manifest`
- `GET /api/local-index` · `POST /api/local-index/scan`
- `GET /api/media/derivatives` · `GET /api/media/{id}/derivative` · `GET /api/gallery` (keyset)
- `GET /api/spatial/providers` · `/api/spatial/dossier/{id}` · `/api/spatial/export/{id}` · `/api/spatial/map/{id}` · `/api/spatial/layers/{id}` · `/api/spatial/camera-pairs/{id}`

## Image Desk (new)
- `GET /api/desk/catalog` · `GET /api/desk/sources` · `POST /api/desk/derive`
- `GET /api/desk/derivatives` · `GET /api/desk/derivative/{id}` · `DELETE /api/desk/derivative/{id}`
- `GET /desk/<file>` — derivative files
