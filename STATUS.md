# Visual Archive — STATUS (2026-12-31)

Classifications: BUILT AND TESTED · BUILT, NOT FULLY TESTED · PARTIALLY IMPLEMENTED ·
CONNECTED, NOT VERIFIED · DISCOVERY ONLY · BLOCKED · NOT STARTED.

## Infrastructure

| Item | Class | Evidence |
|---|---|---|
| Docker container `wne-visarchive` running, port 18904, loopback | BUILT AND TESTED | `docker compose ps` → Up (healthy); `/health` ok |
| Restart survives, data persists | BUILT AND TESTED | `docker compose restart` → still 16 gallery events, 60 articles, 230 nexus events |
| Backup / restore scripts | BUILT, NOT FULLY TESTED | `BACKUP-DATABASE.bat` written; running the .bat under cmd not yet exercised end to end |
| Health, capabilities, ping, manifest | BUILT AND TESTED | `/health`, `/capabilities`, `/api/integration/ping`, `/api/manifest/download` |
| `.venv` in repo | BROKEN | no pyvenv.cfg — system Python 3.12 used for native; container is self-contained |
| Tests | BUILT AND TESTED | 105 passed, 1 skipped (fresh temp DB) |

## Archive content

| Item | Class |
|---|---|
| 67 events × 6 segments | BUILT AND TESTED |
| 16 curated galleries (curated picks + 102 QC-passed crawled derivatives merged) | BUILT AND TESTED |
| Case records (31) with status vocabulary | BUILT AND TESTED |
| Nexus map (230 / 93 / 47 / 9 / 197) | BUILT AND TESTED |
| Warren Commission hearings (14 volumes, ~26 MB, FTS5) | BUILT AND TESTED — search "Oswald" returns hits |
| Other JFK primary documents / NARA / exhibits | NOT STARTED |
| `N:\vis` media archive | BLOCKED — drive not mounted; local picks gallery still present in `static/gallery` |
| Rights / authenticity fields | BUILT AND TESTED |

## Image Desk

| Item | Class |
|---|---|
| Backend ops (15), presets (8), derive/list/delete API | BUILT AND TESTED (4 tests, live HTTP derive in container) |
| Studio UI (sources, preview, presets, sliders, label, category) | BUILT AND TESTED — inspected via browser |
| Source immutability | BUILT AND TESTED — SHA-256 before/after, test asserts unchanged |
| Layers / masks / compositing / cutouts / subject isolation | NOT STARTED |
| AI subject segmentation (SAM etc.) | NOT STARTED (no local model) |

## Video

| Item | Class |
|---|---|
| Video probe, keyframes, scenes, transcripts | NOT STARTED |

## Social / external

| Item | Class |
|---|---|
| `/api/leads/inbound` contract for hunters | BUILT AND TESTED (API); CONNECTED, NOT VERIFIED (no peer service) |
| Social Media Hunter / X Hunter / Montage Hunter | NOT STARTED on their side |
| WNE adapters to Story Engine / Timeline / Nexus | CONNECTED, NOT VERIFIED — contracts/docs exist, no live test |

## Design

| Item | Class |
|---|---|
| 5-workspace nav, light/dark, gallery, present mode, Nexus, Image Desk UI | BUILT — inspected by screenshot |
| Onboarding, typography system, mobile audit | PARTIALLY IMPLEMENTED |
