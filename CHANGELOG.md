# Changelog

## 2.9.0 — build 2026-12-31 (Docker recovery + Image Desk + real JFK documents)

### Added
- `desk.py` — Image Desk: 15 Pillow operations, 8 presets, recipe/reason/hash records,
  `/api/desk/*` routes, Studio → Image Desk UI (nav regrouped into Explore / Collections /
  Evidence / Studio / Geography / System).
- `tests/test_desk.py` — source never modified, path escape rejected, recipe persisted.
- `build/ingest_warren.py` — ingest the 14 Project Gutenberg Warren Commission hearing volumes
  (public domain) into `articles` + FTS5 (60 articles total; ~26 MB text).
- Docker runtime scripts: START/STOP/RESTART-DOCKER, STATUS, BACKUP/RESTORE-DATABASE, UPDATE.
- Docs: README, ARCHITECTURE, STATUS, IMAGE-DESK, RIGHTS-AND-AUTHENTICITY, NEEDS, ROADMAP,
  MISSION-CONTROL-HANDOFF, CHANGELOG.

### Fixed
- Container now boots with a seeded volume (the old `wne-visarchive_va-data` volume was replaced
  by `visual_archive_va-data`; DB + derivatives copied in).
- `image_desk` derivative file paths migrated from absolute Windows paths to relative.
- Broken derivatives (10, missing files) removed from DB; 102 usable derivatives remain.
- Restored 42 tracked files that had been deleted from the working tree (docs, app-manifests,
  qc_agent.py, link_registry.json, tests, featured covers), and unindexed the 302 stale
  derivative-cache blobs.

## 2.9.0 — 2026-12-02 (Nexus map + crawler)
- Nexus research map imported (230 events / 93 nodes / 47 relationships / 9 claims).
- Gallery crawler with QC gate and relevance gate; 131 keyword-noise derivatives purged.
- Fixed duplicate top-level definitions that shadowed fixes.

## Earlier
See RELEASE-NOTES-v2.5..v2.9.md.
