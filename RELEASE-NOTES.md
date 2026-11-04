# WNE Visual Archive 2.4.0 — Integrity and Mission Control handshake

## Changes
- New `GET /health` and `GET /capabilities` read-only endpoints.
- New `GET /api/integrity/provenance?limit=200` reports missing attribution, source URL, dates, rights, and missing local originals.
- New `GET /api/integrity/duplicates?limit=150&threshold=6` computes local dHash near-duplicate review candidates. Does not alter files or authenticate an image.
- Adds Mission Control integration manifest in `app-manifests/`.
- Preserves existing event, collection, spatial, authenticity and discovery endpoints.

## Scope and limitations
- Integrity checks cover existing imported asset records, not every source catalog or external archive.
- Duplicate checks are on-demand and bounded; large collections need a persistent hash index later.
- No Windows host deployment, autonomous job dispatch, Scout handoff receiver, or production migration has been verified.
- Existing database initialization is unchanged; no new schema migration.

## Backup / rollback
1. Stop the old service; back up the complete `data/` directory including SQLite WAL/SHM and originals.
2. Unzip v2.4 to a NEW folder and point `WNE_ARCHIVE_DATA` at the existing data directory only after backup.
3. Start and test `/health`, `/capabilities`, `/api/system/status`, `/api/integrity/provenance`, `/api/integrity/duplicates`.
4. Roll back by stopping v2.4 and restarting v2.3 with the backed-up data.

## Next
M1 full collection-wide provenance and rights review; M2 indexed dHash with reviewer workflow; M3 spatial uncertainty schema and approved handoffs.
