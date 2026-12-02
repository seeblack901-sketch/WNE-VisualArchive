# WNE Archive Locations — Complete Register

**Generated:** 2026-11-24 · **Scan method:** filesystem walk (file count + byte total)

Every WNE media, source, and project archive, where it lives, and what belongs there.

---

## 1. Primary media archive — `N:\vis` (2.99 GB, 629 files)

**The canonical visual evidence archive.** Twelve event albums, flat and browsable.

| Album | Files | Size | WNE event |
|---|---|---|---|
| `01_EARLY_VEGAS_MOB` | 30 | 0.69 GB | `meyer-lansky` (Vegas) |
| `02_HAVANA_MOB_CUBA` | 12 | 0.01 GB | `meyer-lansky` (Cuba) |
| `03_RFK_1968` | 30 | 0.21 GB | `rfk` |
| `04_COINTELPRO` | 56 | 1.30 GB | `government-influence` / `mlk` |
| `05_COUNTERCULTURE` | 17 | 0.07 GB | *(no exact event — cultural context)* |
| `06_PRESIDENTS` | 45 | 0.16 GB | *(spans 16 presidential records)* |
| `07_ISRAEL_1948` | 6 | 0.07 GB | `israel-1948` |
| `08_GOVERNMENT_INFLUENCE` | 3 | 0.04 GB | `government-influence` |
| `09_MEDIA_INFLUENCE` | 2 | 0.02 GB | `media-influence` |
| `10_IRAN_FOREIGN_POLICY` | 2 | 0.05 GB | `israel-russia-sanctions` |
| `11_AMERICANS_KILLED` | 1 | 0.01 GB | `americans-killed` |
| `12_USS_LIBERTY` | 2 | 0.03 GB | `uss-liberty` |

**Support files**
- `N:\vis\ASSET_MANIFEST.csv` — 2,604 rows. Columns: album, subcategory, filename, title, date, people, location, source, source_url, download_url, width, height, bytes, mime, license, rights_note, wne_topic
- `N:\vis\ASSET_AUDIT.csv` — 107 rows. Quality-gate results (resolution, megapixels, quality, issue)
- `N:\vis\ROUTING_LEDGER.json` — per-file routing audit: rationale, rights, provenance type, SHA-256, ffprobe evidence
- `N:\vis\QC\` — identification contact sheets
- `N:\vis\assets\zingo-game\`, `N:\vis\refs\first-zionist-congress\` — game and reference material
- `N:\vis\presets\` — reserved, empty

**Source mix:** Wikimedia Commons (1,656) · Library of Congress (563) · NARA (295) · Internet Archive (72)

---

## 2. Visual Archive runtime — `M:\WNE\Visual_Archive` (602 files)

**Canonical app.** This is what runs on port 18904.

- `app.py` — 2,500 lines, all endpoints
- `static\index.html` — single-file frontend
- `data\archive.sqlite3` — the database (events, assets, candidates, articles, quotes, claims, memberships)
- `data\originals\`, `data\thumbs\`, `data\display_variants\`
- `event_collections.json` — 67 events × 6 segments
- `link_registry.json` — 66 sources with health classes
- `event_sources.json` — per-event specialist routing
- `Dockerfile`, `docker-compose.yml`, `START-DOCKER.bat`
- `ops\watchdog.py` — health-check supervisor
- `JFK-POINTER-PACK\jfk-adversarial-packet.json`
- `tests\` — 93 tests

---

## 3. WNE services root — `M:\WNE` (16.95 GB, 8,061 files)

~45 service and version folders. The ones that hold data:

| Folder | Size | Holds |
|---|---|---|
| `.LIBA\` | **8.61 GB** | Largest archive. `LIBA_DATA`, `LIBA_DATA_staging324`, `LIBA_backups`, WNE_LIBA 2.0–3.18 |
| `.Roster\` | 0.95 GB | 682 files — per-person folders (Netanyahu, Jeffries, …) |
| `.ALEXANDRIA\` | 0.63 GB | Alexandria research builds |
| `Visual_Archive\` | — | **Canonical** (see §2) |
| `.VOICE VAULT\` | 0.20 GB | Voice assets |
| `WNE Obsidian Test Vault Hermes\` | 0.17 GB | Obsidian vault (412 files) |
| `.3DVR\` | 0.10 GB | CHRONOS, EnemiesVR Unreal projects |
| `.INVESTISTIGAION SOURCES & LISTEING\` | 0.08 GB | `WNE_Influence_Registry_v3`, `wne_source_hub_v02` |
| `.MASTER SOURCE INTEL\` | 0.01 GB | `connectors\`, `data\`, `rag\`, `mcp\`, `agents\`, `handoff\` |
| `.DISCOVERY\` | — | `WNE_Discovery_922_Hermes`, source-citation packager |
| `.ARTICLES\` | — | Article Finder builds |
| `.RSS SOCIALS X REDDIT\` | — | **Empty** — the intended Social Media Hunter / X Hunter landing zone |
| `.MISSION CONTROL\` | — | Mission Control v01–v08 |
| `.TIMELINE ENGINE\` | — | Timeline v1.8.1 – v18, Cinematic, Lab |
| `.STORY ENGINE\` | — | Story Engine v11–v12 |
| `.WIKI\` | — | AI Wiki 1.0, wnewiki v0.7 |
| `.CREATIVE\` | — | Creative Studio v03–v13, ComfyUI bridge |
| `.RELATIONSHIP NEXUS\`, `.ZINGO\`, `.WEBUI\`, `.UI\` | — | Supporting services |
| `whispering-tiger-ui-1.3.11.2-win\` | 1.26 GB | Whisper/transcription tooling |

---

## 4. Legacy Visual Archive versions — `M:\WNE\.VISUAL ARCHIVE` (292 files)

Superseded, **read-only**, do not delete without a manifest: `Visual-Archive-v2.0`, `WNE_Visual_Archive_v2.4` … `v2.7`, `v2.7-backup-portfix-20261020`, `wne-visual-archive-v0.2` … `v1.6`.
Release zips: `M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.9.zip`.

---

## 5. Project workspace — `C:\Users\skylerdt\Documents\Default Project`

| Folder | Size | Holds |
|---|---|---|
| `10-PROJECTS\` | **9.94 GB** | 27 service projects: WNE-AI-Wiki, Alexandria, Article-Finder, Creative-Studio, Debate, Deep-Research-Engine, LIBA, Nexus, Presentation-Studio, Scanner, Story-Engine, ThreeJS, Timeline, Scout-Director, GAZA-Damage-Dossier, VR-911-Reference, WNE-Asset-Lab, SyncRepo |
| `40-ASSETS\` | 2.01 GB | 3d, blender, brand, renders, screenshots, showcase, svg, visual-boards, zingo-cards |
| `70-ARCHIVES\` | 0.77 GB | WNE-Article-Finder, WNE-Creative-Studio, WNE-Story-Engine, agents, photos |
| `30-SOURCE-MATERIAL\` | 0.12 GB | Business-Source-Documents, notes, research |
| `SyncRepo\` | 0.05 GB | **Coordination hub** — contracts, registry, services/, docs |
| `wne-asset-library\` | — | backgrounds, branding, icons |

---

## 6. Sync Hub — `C:\Users\skylerdt\Documents\Default Project\SyncRepo` (342 tracked files)

- `services\` — ai-wiki, alexandria, article-finder, shared (5 agent manifests), story-engine, visual-archive
- `contracts\`, `registry\`, `docs\`
- `INTEGRATION-MAP.md`, `SERVICES.md`, `STATUS.md`, `ROADMAP.md`

---

## 7. Where each asset type lives (quick rule)

| I want to find… | Go to |
|---|---|
| A photograph or clip for an event | `N:\vis\<NN_EVENT>\<NN_SUBCATEGORY>\` |
| The manifest of everything with rights | `N:\vis\ASSET_MANIFEST.csv` |
| Why a file was routed where it was | `N:\vis\ROUTING_LEDGER.json` |
| Files the quality gate rejected | `N:\vis\ASSET_AUDIT.csv` |
| The live app / database | `M:\WNE\Visual_Archive\` |
| Extracted articles, quotes, claims | `M:\WNE\Visual_Archive\data\archive.sqlite3` (tables `articles`, `quotes`, `claims`) |
| The biggest data archive | `M:\WNE\.LIBA\` |
| People photo folders | `M:\WNE\.Roster\` |
| Brand, renders, visual boards | `Default Project\40-ASSETS\` |
| Cross-service contracts and status | `Default Project\SyncRepo\` |

---

## 8. Known gaps in this register

- `.RSS SOCIALS X REDDIT\` is **empty** — Social Media Hunter and X Hunter have no landing zone yet
- `.LIBA\` holds 8.61 GB but its internal layout is not yet mapped into WNE event ids
- `.Roster\` holds 682 people folders with no index linking them to events, or events to them
- The 16 presidential records in `06_PRESIDENTS` map to 16 separate WNE events, not one — the album is organisational, not evidential
