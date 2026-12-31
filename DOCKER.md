# Docker runtime

Container `wne-visarchive` (compose project `visual_archive`), image `wne-visarchive:2.9.0`.
Port 18904 → `127.0.0.1:18904` only. Data in named volume `visual_archive_va-data` → `/app/data`.
Video sources: `./samples/videos` → `/sources` (read-only). Image includes ffmpeg, ffprobe, tesseract-ocr.

```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat
```

## Why a named volume

SQLite WAL needs POSIX shared memory; a Windows bind mount cannot provide it. The DB lives in the
named volume. `connect()` falls back to a TRUNCATE journal when WAL is unavailable.

## Seeding the volume from the native database

```cmd
docker compose stop
docker run --rm -v visual_archive_va-data:/d -v M:\WNE\Visual_Archive\data:/src:ro alpine:3.20 sh -c "rm -f /d/archive.sqlite3*; cp /src/archive.sqlite3 /d/archive.sqlite3; cp -r /src/contact_sheets/. /d/contact_sheets/ 2>/dev/null; cp -r /src/video/. /d/video/ 2>/dev/null; chown -R 10001:10001 /d; chmod -R u+rwX /d"
docker compose start
```

Pulling the live DB back to the native folder (after `PRAGMA wal_checkpoint(TRUNCATE)`):

```cmd
docker exec wne-visarchive python -c "import sqlite3; c=sqlite3.connect('/app/data/archive.sqlite3'); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()"
docker cp wne-visarchive:/app/data/archive.sqlite3 data\archive.sqlite3
```

## Backup / restore / update

- `BACKUP-DATABASE.bat` — checkpoint WAL, copy `/app/data/archive.sqlite3` into `backups\archive-<date>-<time>.sqlite3`.
- `RESTORE-DATABASE.bat path` — stop, copy backup into the container, start, replace DB (clear WAL/SHM), restart.
- `UPDATE.bat` — `git pull`, rebuild, restart, health check.
- `STATUS.bat` — compose ps + health + system status.

Both backup and restore were run on 2026-12-31 and verified (see STATUS.md).

## Disk space

Docker Desktop's VHDX grows with images/build cache. On 2026-12-31 a build of the ffmpeg layer
crashed the engine (`There is not enough space on the disk` in the backend log) while C: was
nearly full. Recovery: `pip cache purge` (7 GB), `docker builder prune -af` (20 GB), restart
Docker Desktop (`C:\Users\skylerdt\AppData\Local\Programs\DockerDesktop\Docker Desktop.exe`).
Check `Get-PSDrive C` and `docker system df` before big builds.

## Notes

- Non-root container user `wne` (uid 10001), `restart: unless-stopped`.
- Health check: `curl -fsS http://127.0.0.1:18904/health`.
- Inside the container, host loopback services are reachable as `host.docker.internal` (used by
  `/api/integration/peers` fallback).
- `samples/videos` files can be added without rebuilding: the bind mount makes them visible at
  `/sources` immediately; then POST `/api/video/ingest`.
