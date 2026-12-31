# Docker runtime

Container `wne-visarchive` (compose project `visual_archive`), image `wne-visarchive:2.9.0`.
Port 18904 → `127.0.0.1:18904` only. Data in named volume `visual_archive_va-data` → `/app/data`.

```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat
```

## Why a named volume

SQLite WAL needs POSIX shared memory; a Windows bind mount cannot provide it (disk I/O error /
readonly database). The DB lives in the named volume. `connect()` falls back to a TRUNCATE
journal when WAL is unavailable.

## Seeding the volume from the native database

The container DB must be copied in from `M:\WNE\Visual_Archive\data`:

```cmd
docker compose stop
docker run --rm -v visual_archive_va-data:/d -v M:\WNE\Visual_Archive\data:/src:ro alpine:3.20 sh -c "rm -f /d/archive.sqlite3*; cp /src/archive.sqlite3 /d/archive.sqlite3; chown 10001:10001 /d/archive.sqlite3; chmod u+rw /d/archive.sqlite3"
docker compose start
```

Derivatives: `/src/derivatives` → `/d/derivatives` (copy with `cp -r /src/derivatives/. /d/derivatives/` and chown).

Fresh DB (no copy): `docker compose up -d` creates a new DB and seeds the Nexus map + case records
from `nexus_seed.json`.

## Backup / restore / update

- `BACKUP-DATABASE.bat` — copies `/app/data/archive.sqlite3` into `backups/`.
- `RESTORE-DATABASE.bat path` — copies a backup back into the volume and restarts.
- `UPDATE.bat` — `git pull`, rebuild, restart, health check.
- `STATUS.bat` — ps + health + system status.

## Notes

- Non-root container user `wne` (uid 10001), `restart: unless-stopped`.
- Health check: `curl -fsS http://127.0.0.1:18904/health`.
- The image contains no ffmpeg; video processing is not built.
