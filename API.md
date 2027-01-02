# API map

Base: `http://127.0.0.1:18904` (loopback). OpenAPI: `/docs`. All read routes are GET unless noted.

## System
- `GET /health` · `GET /capabilities` · `GET /api/system/status` · `GET /api/integration/ping` · `GET /api/manifest/download` · `GET /api/integration/manifest`
- `GET /api/integration/peers` · `GET /api/integration/peers/config` — live peer health probes

## Archive & discovery
- `GET /api/events` · `GET /api/events/{id}/segments` · `GET /api/events/{id}/sources` · `GET /api/events/{id}/research-plan`
- `GET /api/events/{id}/readiness` — how much material this archive holds (11 dimensions)
- `GET /api/atlas` · `GET /api/featured` · `GET /api/featured/{id}` · `GET /api/dossiers/{id}`
- `GET /api/incidents` · `GET /api/archive-map` · `GET /api/sources` · `GET /api/link-registry` · `GET /api/providers/health`
- `GET /api/discover` · `POST /api/discover/save` · `GET /api/discover/providers`
- `GET /api/search` (events, assets, candidates, text, plus gallery, cases, videos, nexus) · `GET /api/wayback/recover`
- `GET /api/events/{id}/collections` · `POST /api/collections/assign` · `GET /api/events/{id}/collections/{cid}/records`
- `POST /api/collections/scout` (+ `/save`, `/multi`, `/smart`)
- `GET /api/events/{id}/triage` · `POST /api/events/triage/assign`
- `GET /api/events/{id}/collections/coverage` · `GET /api/events/{id}/collections/manifest`
- `GET /api/export/story-engine/{id}` · `/api/export/timeline/{id}` · `/api/export/dossier/{id}`

## Gallery / Nexus / Cases / Leads
- `GET /api/gallery/events` · `GET /api/gallery/{event_id}` · `GET /api/gallery/search?q=`
- `GET /api/nexus/summary` · `/api/nexus/events` · `/api/nexus/graph` · `/api/nexus/claims` · `/api/nexus/tracker`
- `GET /api/case-records` · `GET /api/case-records/{id}`
- `GET /api/leads/routing` · `POST /api/leads/inbound` (metadata-only inbound leads)

## Wikimedia Commons categories
- `GET /api/commons/categories?event_id=` — curated Commons categories for an event (verified list)
- `GET /api/commons/category?title=Category:...&limit=24` — files in a category (thumbnail 1280 px, licence, artist, date)
- `POST /api/commons/harvest` `{event_id, category, limit<=30}` (`run_now=1`) — job `commons_harvest`: gated gallery derivatives from a Commons category
- Job kind `commons_harvest` is listed in `/api/jobs/kinds`

## Discovery providers
- Live: `loc`, `locpictures`, `commons`, `openverse`, `flickr`, `internetarchive`, `smithsonian`, `aic`, `cleveland` (art museums only in `all` / art queries)
- `GET /api/discover/providers` — each catalog with `active` and `configured`
- `GET /api/discover?q=&provider=smart|all|<id>` — `provider_status` per source, `partial`, `catalog_links`
- `POST /api/collections/scout/multi` — providers list extended to `locpictures`, `openverse`, `flickr`, `smithsonian`

## WNE Cite
- `GET /api/cite/{cite_id}` · `GET /api/cite/{cite_id}/formats` · `POST /api/cite/{cite_id}/check` · `GET /cite/{cite_id}` (HTML card)
- `GET /api/evidence-pack/{event_id}?format=md|json` — event Evidence Pack
- `GET /api/kpis` — scoreboard (readiness levels, galleries, jobs, cite checks)
- Cite ids: `wne:va:<p|lp|v|k|q|a|c|cr|nx>:<id>` — see CITE.md

## Text layer
- `GET /api/text/search?q=&type=` · `GET /api/text/stats` · `POST /api/text/ingest` · `POST /api/text/claims` · `GET /api/phrase-timeline`

## Media, assets, spatial
- `GET /api/assets` · `POST /api/assets/upload` · `GET /api/assets/{id}` · `PATCH /api/assets/{id}` · `GET /api/assets/{id}/download` · `GET /api/assets/{id}/obsidian`
- `GET /api/stats` · `GET /api/authenticity` · `PATCH /api/authenticity/{collection}/{record_id}`
- `GET /api/candidates` · `POST /api/candidates` · `POST /api/candidates/decision` · `GET /api/candidates/manifest`
- `GET /api/local-index` · `POST /api/local-index/scan`
- `GET /api/media/derivatives` · `GET /api/media/{id}/derivative` · `GET /api/gallery`
- `GET /api/spatial/providers` · `/api/spatial/dossier/{id}` · `POST /api/spatial/leads` · `/api/spatial/export/{id}` · `/api/spatial/map/{id}` · `/api/spatial/layers/{id}` · `/api/spatial/camera-pairs/{id}`

## Image Desk
- `GET /api/desk/catalog` · `GET /api/desk/sources` · `POST /api/desk/derive`
- `GET /api/desk/derivatives` · `GET /api/desk/derivative/{id}` · `DELETE /api/desk/derivative/{id}`
- `GET /desk/<file>` — derivative files

## Jobs
- `GET /api/jobs?status=&kind=&limit=` · `POST /api/jobs?run_now=1` · `GET /api/jobs/kinds` · `GET /api/jobs/{id}`
- Job kinds: `contact_sheet` `{event_id, title?, subtitle?, columns?, cell?, max_photos?}`; `ocr` `{source, lang?}`; `video_probe` `{path, event_id, title?, rights?}`; `video_keyframes` `{video_id, interval?, scene_threshold?, width?}`

## Contact sheets
- `POST /api/contact-sheets` `{event_id, title?, subtitle?, columns?, cell?, max_photos?}` (default `run_now=1`) → `{job, result:{id,url,count,width,height}}`
- `GET /api/contact-sheets?event_id=` · `GET /api/contact-sheets/{id}` · `DELETE /api/contact-sheets/{id}`
- `GET /sheets/<file>` — contact sheet image

## OCR
- `POST /api/ocr` `{source, lang?}` (source under `static/gallery/`, `data/derivatives/`, `data/display_variants/`, `data/originals/`) → `{job, result:{id,chars,preview}}`
- `GET /api/ocr?source=` · `GET /api/ocr/{id}`

## Video & Film
- `GET /api/video/catalog?event_id=` · `GET /api/video/sources`
- `POST /api/video/ingest` `{path, event_id, title?, rights?}` → `{job, result:{video_id, sha256, duration_s, width, height, fps, video_codec, audio_codec, …}}`
- `POST /api/video/{id}/keyframes?run_now=1&interval=10&scene_threshold=0.30&width=640`
- `GET /api/video/{id}` — probe, keyframes (url + timestamp), transcript
- `POST /api/video/{id}/transcript` — `{segments:[{start_s,end_s,text,speaker}]}` or `{srt|vtt}` or `{text}` (+ `source`)
- `GET /api/video/search?q=` — FTS5 transcript search with timestamps
- `GET /video/<video_id>/<file>.jpg` — keyframes
