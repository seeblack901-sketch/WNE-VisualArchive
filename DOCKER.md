# WNE Visual Archive — Docker

## Start
```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat
```
- Image `wne-visarchive:2.9.0`, container `wne-visarchive`
- Bound to `127.0.0.1:18904` (loopback only)
- Data in the named Docker volume `wne-visarchive_va-data` → `/app/data`
- Healthcheck: `curl -fsS http://127.0.0.1:18904/health`

## Why a named volume, not a Windows bind mount
SQLite's WAL journal needs POSIX shared memory. A bind mount over Docker Desktop's
9p/gRPC filesystem cannot provide it, so a bind-mounted database fails at boot with
`disk I/O error` or `attempt to write a readonly database`. The named volume lives in
the Linux VM and behaves correctly. `connect()` also falls back from WAL to a rollback
journal if WAL is unavailable, so the app still starts on exotic filesystems.

## Seeding the container from the native database
The container starts with an empty database. To copy the live corpus across:
```cmd
docker stop wne-visarchive
docker run --rm -v wne-visarchive_va-data:/data -v M:\WNE\Visual_Archive\data:/src:ro alpine:3.20 sh -c "rm -f /data/archive.sqlite3* && cp /src/archive.sqlite3 /data/archive.sqlite3 && chown -R 10001:10001 /data && chmod -R u+rwX /data"
docker start wne-visarchive
```
`chown` matters: files copied off a Windows share arrive read-only for the container's
non-root user (uid 10001), and the app then cannot write.

Or seed the case records directly:
```cmd
docker exec wne-visarchive python build/seed_case_records.py
```

## Endpoints
- Health `GET /health`
- Gallery `GET /api/gallery/events`, `GET /api/gallery/{event_id}`, `GET /api/gallery/search`
- Case records `GET /api/case-records`
- Text `GET /api/text/search`, `GET /api/text/stats`, `POST /api/text/ingest`
- Collector routing `GET /api/leads/routing`, `POST /api/leads/inbound`
- Segments `GET /api/events/{event_id}/segments`
- Link registry `GET /api/link-registry`, provider health `GET /api/providers/health`
- Wayback `GET /api/wayback/recover`
- Discovery `GET /api/discover?q=...`

## Rebuild after a code change
```cmd
docker compose up -d --build
```
Then re-seed the database if the schema changed.

## Mission Control registration
- app_id `wne-visarchive`
- health `GET /health`
- capabilities `GET /capabilities`
- manifest `GET /api/manifest/download`
- integration ping `GET /api/integration/ping`
