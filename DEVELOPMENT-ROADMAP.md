# Development Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Audit, preservation, baseline | DONE (2026-12-31) — server was down; 344 tracked files restored; derivative cache paths migrated; DB seeded |
| 1 | Server recovery in Docker | DONE — `wne-visarchive` healthy on 18904, restart policy unless-stopped, volume persisted, batch scripts created |
| 2 | Foundation and organization | PARTIAL — schema additions (image_desk), workspace nav regrouped, scripts moved into `build/`; job runner not built |
| 3 | Image Desk | BUILT AND TESTED — 15 operations, 8 presets, derivative records, UI, 4 tests |
| 4 | Real content (JFK) | PARTIAL — 14 Warren Commission hearing volumes ingested (public domain, FTS5); no OCR; other connectors not added |
| 5 | Video + Social Media | NOT STARTED — no keyframes, scenes, transcripts; Social Media Hunter absent |
| 6 | Spatial + 3D | EXISTING SCAFFOLD (spatial leads/map endpoints), not extended |
| 7 | Visual experience | PARTIAL — 5-workspace nav, Studio/Image Desk UI, gallery, present mode; typography/onboarding not finished |
| 8 | WNE integration | PARTIAL — manifest + handoff docs; adapters untested against live peers |
| 9 | Validation | PARTIAL — 105 tests pass, Docker restart verified, image outputs visually inspected |

## Next

1. Video: ffprobe/keyframes via ffmpeg; transcripts via faster-whisper (needs install).
2. OCR for scanned PDFs (MinerU / Tesseract).
3. Background jobs: a `jobs` table with resumable processing (crawl, ingest, OCR, derivatives).
4. More real JFK content — exhibits volumes, NARA records, film frames.
5. Image Desk: layers, masks, contact sheets.
6. Social Media Hunter integration test against a live instance.
