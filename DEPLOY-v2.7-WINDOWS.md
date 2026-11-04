# Visual Archive v2.7 Windows deployment

1. Stop the existing Visual Archive server with Ctrl+C. Do not run two versions on port 18904.
2. Back up the entire installed `data` directory, including SQLite databases and original media.
3. Extract this ZIP into a new folder; do not overwrite your running installation.
4. Follow existing `DEPLOY-WINDOWS.md` for restoring the local data folder and launching `START-WINDOWS.bat`.
5. Open `http://127.0.0.1:18904/api/system/status` and confirm version 2.7.0. Hard-refresh the browser (Ctrl+Shift+R).
6. Open Discovery and click FIND EVIDENCE. Use Load more explicitly. Check Gallery and existing collections.
7. If issues occur, stop v2.7 and restart the previous folder with the backed-up data.

This ZIP is a local release package, not a remote deployment to your Windows machine.
