# WNE Visual Archive v2.5 — Windows 11 deployment

1. Stop v2.4 in its console using Ctrl+C. Ensure port 18904 is free.
2. Back up your entire existing `data` folder **while stopped**, including SQLite database, WAL/SHM, and originals. Do not overwrite or move originals.
3. Extract this ZIP to a **new** folder. It intentionally does not include a live database.
4. To reuse an existing archive, either copy your backed-up data folder into the new release folder, or set the `WNE_ARCHIVE_DATA` environment variable to the existing data folder. Avoid pointing two simultaneously running versions at the same database.
5. Run `START-WINDOWS.bat`. Verify `http://127.0.0.1:18904/health` reports version 2.5.0.
6. Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\TEST-V25-WINDOWS.ps1`.
7. Inspect `/api/integrity/summary` for metadata gaps.
8. Optional explicit cache rebuild: `Invoke-RestMethod -Method Post 'http://127.0.0.1:18904/api/integrity/reindex-local?limit=250'` in PowerShell. It reads local originals and writes **only** hash-cache rows in SQLite.
9. View candidate duplicates at `http://127.0.0.1:18904/api/integrity/indexed-duplicates?limit=500&threshold=6`.

Rollback: stop v2.5, restore your complete pre-upgrade backup, and start v2.4. No automatic job dispatch or external download is enabled.

If `WinError 10054` appears but `/health` remains 200 OK, this is often a disconnected local HTTP client, not a server failure. If the process exits or requests fail repeatedly, collect the full log and check which client makes the requests.
