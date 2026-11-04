# WNE Visual Archive 2.5.0 — local index and integrity reporting

## Changes
- Added `GET /api/integrity/summary`: all-asset metadata completeness and event coverage counts.
- Added `POST /api/integrity/reindex-local?limit=250`: user-triggered incremental 64-bit dHash cache; skips unchanged local image files based on path/size/mtime.
- Added `GET /api/integrity/indexed-duplicates?limit=500&threshold=6`: cached near-duplicate candidates, requiring human review.
- Corrected outdated 2.0 title in the Windows launcher.
- Updated `/health`, `/capabilities`, and integration manifest version to 2.5.0.

## Windows log interpretation
`GET /health 200 OK` confirms the server was reachable. An intermittent `ConnectionResetError: [WinError 10054]` in an asyncio Proactor callback usually means a client disconnected abruptly; by itself it does not indicate archive corruption or server failure. Do not suppress all connection errors. Investigate if the server stops, health checks fail, or requests consistently error.

## Migration / rollback
- Stop v2.4 before starting v2.5; only one process can bind port 18904.
- Back up the *entire* existing data directory with the server stopped, including `archive.sqlite3`, WAL/SHM files, and originals.
- Extract v2.5 to a separate folder; set `WNE_ARCHIVE_DATA` to the backed-up existing data location only when ready.
- On startup v2.5 creates only the new `visual_hash_cache` SQLite table; existing rows and originals remain unchanged.
- To roll back, stop v2.5 and run v2.4 against the backed-up pre-migration data. The added cache table is otherwise ignored by older versions.
- The hash index is local and on-demand. Cached results may be stale if files change without reindexing.

## Next milestones
1. Persistent review decisions for duplicate candidates and collection-wide provenance UI.
2. Source-aware visual retrieval and evidence-backed then-and-now camera pair approvals.
3. Documented spatial uncertainty export and approved Scout/Mission Control handoff adapters.

## Deployment scope
This ZIP was built and tested in the assistant environment, not installed on the user's Windows computer. No auto-start, cloud AI, destructive migration, or autonomous downloads.
