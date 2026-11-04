# WNE Visual Archive 1.9 — safe local deployment

1. Stop the **old WNE terminal** with Ctrl+C. Do not stop unrelated Python programs.
2. Extract this ZIP to a **new folder**, not on top of the old version.
3. **Before copying anything**, run `BACKUP-DATABASE.bat` from the old version if it has this utility, or make a full copy of the old `data` directory with the server stopped.
4. Copy the old `data` directory into this new release only while the server is stopped. Do not overwrite the only copy of your data. If using `WNE_ARCHIVE_DATA`, leave it pointed at the same external directory and back it up first.
5. Run `START-WINDOWS.bat`. It refuses to launch if port 18904 is already in use rather than opening an old server.
6. Open `http://127.0.0.1:18904/api/system/status` and confirm `version: 1.9.0`.
7. Open `http://127.0.0.1:18904` and press Ctrl+Shift+R.

## What this release changes
- Clear running-version indicator and server status endpoint.
- Startup conflict detection and environment reuse.
- On-demand consistent SQLite database backup, metadata only.
- JFK specialist collection routing, smart search and authenticity lanes retained.

## Not deployed remotely
This is a packaged local Windows release. No access to your Windows desktop was available, so it was not installed or started on your PC.
