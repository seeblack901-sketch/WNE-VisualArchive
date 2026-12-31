# Development Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Audit, preservation, baseline | DONE — server was down; 344 tracked files restored; derivative paths migrated; DB seeded; 10 broken derivatives removed |
| 1 | Server recovery in Docker | DONE — `wne-visarchive` healthy on 18904; restart policy unless-stopped; volume seeded; backup + restore tested; runtime .bat scripts |
| 2 | Foundation and organization | PARTIAL — job queue (`jobs.py` + worker + API), schema additions (jobs, contact_sheets, ocr_results, video tables), peers registry, tests. `app.py` still a monolith; error handling not refactored |
| 3 | Image Desk | BUILT AND TESTED — 15 operations, 8 presets, derivative records, UI, 5 tests. No layers/compositing/masks |
| 4 | Real content (JFK) | PARTIAL — 14 Warren Commission volumes (~26 MB, FTS5); 3 contact sheets; readiness report; OCR (Tesseract); source expansion: 9 live discovery adapters incl. Openverse, LOC Pictures, Flickr feed, Smithsonian; Wikimedia Commons categories + harvest job feeding event galleries. No NARA/LOC primary-document batches yet, no PDF OCR batch |
| 5 | Video + Social Media | PARTIAL — video probe, interval + scene keyframes, transcript ingest + FTS search, Video UI (4 clips, 80 keyframes, 1 transcript); transcription is a host script; social inbound contract tested; hunter services external/absent |
| 6 | Spatial + 3D | PARTIAL — existing scaffold (spatial_leads, camera_pairs, map/export routes); no GIS ingestion, no uncertainty-aware rendering yet |
| 7 | Visual experience | PARTIAL — 5-workspace nav + Studio pages (Image Desk, Video & Film), light/dark, gallery, present mode; discovery-nav hijack fixed; onboarding/typography polish not done |
| 8 | WNE integration | PARTIAL — manifest + handoff docs; peer probes live (Timeline 2.3, Article Finder 2.0 reachable; Mission Control offline); export endpoints exist but no peer consumes them yet |
| 9 | Validation | PARTIAL — 127 tests pass; Docker restart, backup and restore tested; images/keyframes inspected; video search verified. Cross-app data exchange not tested |

## Next

1. Video: bundle faster-whisper in the image or a small transcription service; fix the AV1 scene pass error; add a video upload endpoint and an inline player.
2. Real JFK primary documents: NARA/LOC item batches, exhibit volumes, OCR of scans (Tesseract batch job).
3. Image Desk: layers, compositing, masks/cutouts, contact-sheet export from the desk.
4. Jobs: job cancel endpoint; progress reporting for long ingest; keep worker idempotent.
5. Social Media Hunter: dedicated leads page + live instance test once the hunter exists.
6. Spatial: ingest georeferenced records for JFK (Dealey Plaza), uncertainty-aware map panel, VR/3D export.
7. WNE adapters: feed Timeline Engine with dated events; Story Engine export consumption test.
8. Structure: split `app.py` into routers; add DATABASE migration helper; error-handling pass.
