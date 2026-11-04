# WNE Visual Archive 2.8 Windows deployment

1. Stop the running Visual Archive service gracefully. Do not stop unrelated Python or ComfyUI processes.
2. Back up the complete active `data` directory, including SQLite WAL/SHM files, originals, thumbnails, and external `WNE_ARCHIVE_DATA` content if configured.
3. Extract `WNE_Visual_Archive_v2.8.zip` to a new folder. Do not overwrite the previous installation.
4. If reusing existing records, point `WNE_ARCHIVE_DATA` at the backed-up data directory only after the backup is complete.
5. Run `START-WINDOWS.bat`. It binds to loopback on port 18904 and refuses to start if that port is occupied.
6. Verify `/health`, `/capabilities`, `/api/system/status`, and `/api/atlas`. Confirm version 2.8.0 and that Atlas topics are marked as scaffolds or unassessed leads.
7. Roll back by stopping 2.8 and restarting the previous installation against the backed-up data.

This release adds no database migration and downloads no external media. The Investigation Atlas is a hierarchy and research backlog, not a claim-verification or archive-ingestion result.
