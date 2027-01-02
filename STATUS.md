# Visual Archive — STATUS (living)

**Updated:** 2026-12-31 (source expansion) · **Version:** 2.9.0 · **Runtime:** Docker `wne-visarchive` on `127.0.0.1:18904` (healthy)
**Classifications:** BUILT AND TESTED · BUILT, NOT FULLY TESTED · PARTIALLY IMPLEMENTED ·
CONNECTED, NOT VERIFIED · DISCOVERY ONLY · BLOCKED · NOT STARTED.

## Infrastructure

| Item | Class | Evidence |
|---|---|---|
| Docker container `wne-visarchive` (compose project `visual_archive`), port 18904 loopback only | BUILT AND TESTED | `docker compose ps` Up (healthy); `/health` ok; image includes ffmpeg + tesseract |
| Restart survives, data persists | BUILT AND TESTED | restart → same counts (16 gallery events, 60 articles, 4 videos, 230 nexus events) |
| Backup (`BACKUP-DATABASE.bat`, WAL checkpoint) | BUILT AND TESTED | produced `backups\archive-20261231-000347.sqlite3` (61.4 MB) |
| Restore (`RESTORE-DATABASE.bat`) | BUILT AND TESTED | restored that backup → health ok, 4 videos, 60 articles, 2 video-search hits |
| Start/stop/restart/status/update scripts | BUILT AND TESTED | `START-DOCKER.bat`, `STOP-DOCKER.bat`, `RESTART-DOCKER.bat`, `STATUS.bat`, `UPDATE.bat` |
| Health, capabilities, ping, manifest, peers | BUILT AND TESTED | `/health`, `/capabilities`, `/api/integration/ping`, `/api/manifest/download`, `/api/integration/peers` |
| `.venv` in repo | BROKEN | no pyvenv.cfg — recreate per INSTALLATION.md; system Python 3.12 used for dev/tests |
| Tests | BUILT AND TESTED | **136 passed, 1 skipped** (`python -m pytest tests -q`, isolated temp data dir) |
| Docker Desktop stability | BLOCKED (once) | engine crashed mid-build when C: ran out of space; freed 7 GB (pip cache) + 20 GB (builder prune), rebuilt ok. Free C: check before builds |

## Archive content

| Item | Class |
|---|---|
| 67 events × 6 segments | BUILT AND TESTED |
| 17 galleries · 140 curated photographs — JFK 25, MLK 16, Meyer Lansky 14, Watergate 13, GWOT 11, RFK 10, USS Liberty 7 | BUILT AND TESTED |
| JFK gallery: 24 photographs | BUILT AND TESTED |
| Case records (31) with status vocabulary | BUILT AND TESTED |
| Nexus map (230 events / 93 nodes / 47 edges / 9 claims / 197 tracker rows) | BUILT AND TESTED |
| Warren Commission hearings — 14 volumes, ~26 MB, FTS5 | BUILT AND TESTED — searches for Oswald / Ruby return hits; 46 other articles/53 quotes/2 claims |
| OCR (Tesseract) on a JFK document image (Warren Commission Exhibit 2580) | BUILT AND TESTED — 2,350 chars extracted, stored in `ocr_results` |
| Contact sheets | BUILT AND TESTED — 4 rendered (JFK 24; JFK expanded 60 photos 1700×2594; USS Liberty 6; MLK 14) |
| Event readiness report | BUILT AND TESTED — JFK = `deep` (9/11 dimensions), USS Liberty = `developing`, Oklahoma City = `empty` |
| `N:\vis` media archive (2.99 GB, 2,604 rows) | BLOCKED — drive not mounted |
| Rights / authenticity fields | BUILT AND TESTED |

## Sources & discovery

| Item | Class | Evidence |
|---|---|---|
| Live discovery adapters (9) | BUILT AND TESTED | `/api/discover?provider=all` returns provider_status for loc, locpictures, commons, openverse, flickr, internetarchive, smithsonian, aic, cleveland |
| Wikimedia Commons search + curated-category fallback | BUILT AND TESTED | "Kennedy assassination" smart → commons 8 (category fallback) after rate limiting; "USS Liberty" → 8 real Commons files |
| Openverse | BUILT AND TESTED | 8 CC results with licence/source strings |
| LOC Prints & Photographs + LOC /photos/ fallback | BUILT AND TESTED | locpictures ≥ 2-6 results; loc fallback when /photos/ 500s |
| Flickr public feed | BUILT AND TESTED | 8 tag-based items (small preview, rights unknown) |
| Smithsonian Open Access | BUILT AND TESTED | DEMO_KEY works; media coverage sparse for these events |
| Commons category harvest job | BUILT AND TESTED | 18 categories harvested; harvest now runs the curation gate; after curation: 140 photographs across 17 events (JFK 25) |
| Gallery curation (`build/curate_gallery.py`, `media_pipeline.curate_candidate`) | BUILT AND TESTED | 275 rows re-measured (sharpness fixed — numpy was missing in image): 107 picked / 168 rejected (documents, page-like, small, bad frame, soft, modern, duplicates, manual) |
| Gallery framing (object-fit: contain on dark matte + curated-only `_gallery_load`) | BUILT AND TESTED | browser screenshot: Israel 1948 4 real photos, JFK 25 |
| `media_pipeline._fetch` Retry-After cap | BUILT AND TESTED | found when a harvest job hung on a 429 header; capped at 15 s |
| Registry | BUILT AND TESTED | 68 sources (added openverse, flickr-feed; loc-pictures marked live/api) |

## WNE Cite (Phase 8)

| Item | Class | Evidence |
|---|---|---|
| Citation objects + formats + `/cite/{id}` card | BUILT AND TESTED | 6 tests; live: photo `wne:va:lp:…` → Chicago/MLA/APA/WNE/credit/permalink; sha256 present |
| Cite-check (`POST /api/cite/{id}/check`) | BUILT AND TESTED | local object → verified; URL check implemented (HTTP status) — no snapshot yet |
| Evidence Pack (`/api/evidence-pack/{id}` md/json) | BUILT AND TESTED | JFK pack rendered; hero button |
| KPI scoreboard (`/api/kpis`) + Health & Docs panel | BUILT AND TESTED | 67 events: 1 deep (JFK), 9 developing, 11 seed, 46 empty; 140 gallery photos; jobs 42 |
| UI Cite modal in gallery lightbox | BUILT AND TESTED | browser screenshot |
| Automatic Wayback snapshot on cite | NOT STARTED | `snapshot_url` column reserved |
| Semantic/CLIP search | NOT STARTED | next in plan |

## Image Desk (Phase 3)

| Item | Class |
|---|---|
| Backend ops (15), presets (8), derive/list/delete API | BUILT AND TESTED (5 tests + live HTTP derive in container) |
| Studio UI (sources, preview, presets, sliders, label, category) | BUILT AND TESTED — browser inspected |
| Source immutability | BUILT AND TESTED — SHA-256 before/after; test asserts unchanged |
| Layers / masks / compositing / cutouts | NOT STARTED |
| AI subject segmentation | NOT STARTED |

## Processing jobs, video, social, peers (this cycle)

| Item | Class | Evidence |
|---|---|---|
| Job queue (`jobs.py`: table, worker thread, retries of abandoned jobs, run_now) | BUILT AND TESTED | 6 unit tests; 37 jobs done in live DB; worker startup hook; running jobs re-queued after restart |
| Contact-sheet job | BUILT AND TESTED | 3 sheets created through API; images inspected |
| OCR job | BUILT AND TESTED | Tesseract in container; 2,350 chars from Exhibit 2580; test with rendered text |
| Video probe + register | BUILT AND TESTED | 4 JFK-related clips: sha256, duration, W×H, fps, codecs |
| Video keyframes (interval + scene) | BUILT AND TESTED | 80 keyframes; scene timestamp 20.833 s parsed correctly |
| Video transcript ingest + FTS search with timestamps | BUILT AND TESTED | 10 segments (faster-whisper base, host); search "Kennedy assassination" → 00:29.99 |
| Video & Film UI page | BUILT AND TESTED | 4 cards, 80 keyframe thumbs, transcript, search box — browser screenshot |
| Transcription inside container | NOT STARTED | host script `build/transcribe_video.py` only (faster-whisper on host) |
| Video upload endpoint | NOT STARTED | files via `samples/videos` mount or `data/videos` |
| Social leads inbound contract `/api/leads/inbound` | BUILT AND TESTED (API) | test post saved, duplicate re-post → existing:1, metadata preserved, rights unknown |
| Social Media Hunter / X Hunter / Montage Hunter services | NOT STARTED (external) | — |
| WNE peer probes `/api/integration/peers` | BUILT AND TESTED | Timeline 2.3 reachable via host.docker.internal; Article Finder 2.0 reachable; Mission Control offline (2/3) |
| WNE adapters (exports to Story Engine / Timeline / Nexus) | CONNECTED, NOT VERIFIED | export JSON endpoints exist; peers do not consume them yet |

## Design

| Item | Class |
|---|---|
| Workspace nav (Explore / Collections / Evidence / Studio / Geography / System), light/dark, gallery, present mode, Nexus, Image Desk, Video & Film | BUILT AND TESTED — screenshots inspected |
| Fixed: async discovery fetch overwrote the page after navigating away | BUILT AND TESTED — guarded by `state.page==='discover'`; verified in browser |
| Sources & Connectors page (live adapters + peers + 68-entry registry w/ filter), Health & Docs rewrite, discovery quick chips, queued-search fix, richer global search (gallery/cases/videos/nexus), Archive Map 500 fix | BUILT AND TESTED — browser-verified |
| Onboarding, typography system, mobile audit | PARTIALLY IMPLEMENTED |

## Completed this cycle — files / change / why / test / result / limits

| Task | Files changed | Why | Test | Result | Limits |
|---|---|---|---|---|---|
| Server recovery in Docker | `Dockerfile`, `docker-compose.yml`, *.bat | directive Phase 1 | compose ps, health, restart, backup/restore | healthy, persisted | — |
| Path migration | DB `media_derivative_files.path` | Docker has no `M:` paths | migrate script + missing-file cleanup | 311 rows relative, 10 broken derivatives removed | — |
| Image Desk | `desk.py`, `app.py`, `static/index.html`, `tests/test_desk.py` | Phase 3 | pytest + live derive + screenshot | works, source unchanged | no layers/masks |
| Warren corpus | `build/ingest_warren.py`, DB | Phase 4 real content | FTS search Oswald/Ruby, phrase timeline | 14 volumes, 60 articles | no OCR of PDFs |
| Jobs framework | `jobs.py`, `app.py`, `tests/test_jobs.py` | Phase 2 job management | unit + API run_now | 17 done jobs | single process worker |
| Contact sheets | `processing.py`, `app.py` | Phase 4 contact sheets | 3 sheets, viewed | jfk 24 photos | none |
| Readiness report | `app.py` | Phase 4 event readiness | API + test | jfk deep 9/11 | heuristic levels |
| OCR | `processing.py`, `app.py`, Dockerfile tesseract | Phase 4 | test rendered text + real doc | 2,350 chars | no PDF OCR |
| Video pipeline | `video.py`, `processing.py`, `build/transcribe_video.py`, `app.py`, `tests/test_video.py` | Phase 5 | 4 clips live, keyframes, transcript, search | 80 frames, 10-seg transcript, search hit | transcription host-only; 1 scene error on AV1 clip |
| Video UI | `static/index.html` | Phase 7 | browser screenshot | cards + search work | no inline player |
| Social inbound | existing endpoint | Phase 5 | test + live POST | saved/deduped | no hunter service |
| Peer probes | `peers.json`, `app.py` | Phase 8 | `/api/integration/peers` | 2/3 reachable | no data exchange yet |
| Discovery page hijack fix | `static/index.html` | bug found in browser check | browser reload + nav + wait | page stays on Video | — |
| Docs set (17) | `*.md` | directive §18 | this list | all present | — |
