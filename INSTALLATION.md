# Installation

**Canonical directory:** `M:\WNE\Visual_Archive`
**Runtime:** Docker Desktop (Linux containers) · compose project `visual_archive` · container `wne-visarchive`

## Prerequisites

- Windows 11 with Docker Desktop installed and the engine running.
- The `M:` drive mounted (the application and its compose file live there).
- Free space on `C:` — Docker's virtual disk can grow large. Check before a rebuild:
  `docker system df`. If `C:` is low, `docker builder prune -af` frees the build cache
  (this was needed once: the engine crashed mid-build when `C:` filled up).

Nothing else is needed to run: the image contains Python 3.12, FastAPI, Pillow,
**ffmpeg/ffprobe** and **tesseract-ocr**.

## Start / stop / check

```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat      :: docker compose up -d --build, then http://127.0.0.1:18904
STATUS.bat            :: compose ps + /health + /api/system/status
STOP-DOCKER.bat       :: stop container (data volume preserved)
RESTART-DOCKER.bat    :: docker compose restart
BACKUP-DATABASE.bat   :: checkpoint WAL, copy DB to backups\archive-<date>.sqlite3
RESTORE-DATABASE.bat backups\archive-<date>.sqlite3
UPDATE.bat            :: git pull, rebuild, restart, health check
```

`docker compose up -d --build` in `M:\WNE\Visual_Archive` is the authoritative way to run.
Port 18904 is bound to `127.0.0.1` only.

## Data and volumes

- Named volume `visual_archive_va-data` → `/app/data` (SQLite database, crawled derivatives,
  Image Desk output `display_variants/`, contact sheets, video keyframes, video transcripts).
- Named volumes are used instead of a bind mount because SQLite WAL needs POSIX shared memory.
- `./samples/videos` → `/sources` (read-only). This is where video files for the video pipeline live.
- The repository does not track the database, derivatives or backups (see `.gitignore`).

### Fresh volume / seeding

- A truly fresh DB auto-creates schema and seeds the Nexus map (230 events) and case records
  from `nexus_seed.json`.
- To copy the full corpus into a fresh volume, use the commands in `DOCKER.md`
  ("Seeding the volume from the native database").
- The live Docker DB can be copied back to the native data directory with
  `docker cp wne-visarchive:/app/data/archive.sqlite3 data/archive.sqlite3` (after a WAL
  checkpoint) — this is how `M:\WNE\Visual_Archive\data` is kept in step.

## Native development (optional)

The repository can run on the host for development. Use system Python 3.12
(`.venv` in the repo is stale and should be recreated before use):

```cmd
cd M:\WNE\Visual_Archive
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 18904
```

Do not run native and Docker against the same database at the same time; the Docker volume is
the authoritative store. The app reads `WNE_ARCHIVE_DATA` to redirect its data directory (the
test suite uses this for isolation).

Host tooling used for optional pipelines:

- **ffmpeg/ffprobe** (host install exists at the WinGet path) and **Tesseract-OCR** are on the host
  too, so the suite's OCR/video tests run there.
- **faster-whisper** on the host (models cached locally: tiny, base, small, medium, large-v3)
  drives `build/transcribe_video.py`. It decodes audio through ffmpeg to avoid a PyAV
  incompatibility in the installed faster-whisper build.

## Verification

```cmd
python -m pytest tests -q          :: 127 passed, 1 skipped (fresh temp data dir per run)
curl http://127.0.0.1:18904/health  :: {"status":"ok","app_id":"wne-visual-archive","version":"2.9.0"}
```

## Environment variables

| Variable | Purpose |
|---|---|
| `WNE_ARCHIVE_DATA` | Data directory (default `/app/data` in Docker, `./data` natively) |
| `WNE_VIDEO_ROOTS` | Extra `os.pathsep`-separated video source roots for the video pipeline |
| `WNE_DISABLE_JOB_WORKER` | Set `1` to stop the background job worker (used by tests) |
| `WNE_TEST_NO_ISOLATE` | Set `1` so tests use the live data dir (not recommended) |

## Troubleshooting

- **Engine not responding after a heavy build**: Docker Desktop's backend log shows
  `There is not enough space on the disk`. Free space (`pip cache purge`,
  `docker builder prune -af`), then restart Docker Desktop.
- **Engine stopped, Windows**: `C:\Users\skylerdt\AppData\Local\Programs\DockerDesktop\Docker Desktop.exe`
  is the launcher (`C:\Program Files\Docker\...` does not exist on this machine).
- **Container starts but the DB looks empty**: compose project name is `visual_archive`, so the
  volume in use is `visual_archive_va-data` (not the older `wne-visarchive_va-data`).
