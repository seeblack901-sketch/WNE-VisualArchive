# Visual Archive — JFK Pointer Pack (read me first)

**Purpose**: Every JFK evidence destination as a verified pointer. No originals downloaded. No claims beyond what the source publishes. Each entry carries health (live / bot_blocked) so the map can degrade gracefully.

**File**: `jfk-adversarial-packet.json` (schema `wne.jfk-pointer-pack.v1`)

## Sections
- `event` — id, name, year, category
- `collections` — 6 research collections (motorcade, then/now, Warren, FBI/SS, Church/HSCA, press)
- `specialist_sources` — 14 sources with health + search URLs (NARA, Sixth Floor, Mary Ferrell, AARC, Portal to Texas, SMU, Digital Commonwealth, King Center, etc.)
- `text_corpus` — 46 articles / 53 quotes / 2 claims with sample rows + search endpoints
- `wayback` — retired JFK page + 5 snapshots available via `/api/wayback/recover`
- `spatial` — 4 Dallas landmarks (approximate, labeled) + 8 GIS providers (USGS, Dallas GIS, OpenTopography, OSM, LOC, HABS, NARA, NLI) — **pointers only, no surveyed data**
- `rights` — rights ladder + authenticity lanes
- `endpoints` — full API map

## What is NOT in this pack (honest)
- No scanned Warren Commission exhibits, no OCR'd FBI reports
- No video keyframes, transcripts, or scene segmentation
- No 3D scans, LiDAR, drone footage, or GIS layers
- No bystander photos ingested (Zapruder, Nix, Muchmore, Bronson, Willis are links only)

## Map usage
Use `spatial.landmarks` as approximate anchors. Use `specialist_sources` search URLs for institutional catalogs. Use `text_corpus` endpoints for phrase search. Everything is a lead until explicitly approved and ingested.
