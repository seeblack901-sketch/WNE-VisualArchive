# WNE Visual Archive — Docker notes

## Build
```cmd
cd M:\WNE\Visual_Archive
START-DOCKER.bat
```

## Endpoints (loopback only)
- Health: http://127.0.0.1:18904/health
- Discovery: http://127.0.0.1:18904/api/discover?q=JFK+Dallas+1963
- Text search: http://127.0.0.1:18904/api/text/search?q=Warren+Commission
- Atlas: http://127.0.0.1:18904/api/atlas
- Wayback recovery: http://127.0.0.1:18904/api/wayback/recover?url=...

## Data persistence
- `./data` is mounted as `/app/data` — SQLite, originals, thumbnails, display variants survive rebuilds.
- Back up `data\archive.sqlite3` regularly (see BACKUP-DATABASE.bat).

## Security posture
- Default bind is `127.0.0.1` only. To serve other WNE engines over LAN, edit `docker-compose.yml`
  ports to `0.0.0.0:18904:18904` and set `WNE_CA_BUNDLE` if behind a TLS-inspecting proxy.
- No auto original downloads. Rights and authenticity lanes enforced in code.

## Mission Control registration
- app_id: `wne-visarchive`
- health: `GET /health` → `{"status":"ok","version":"2.9.0"}`
- capabilities: `GET /capabilities`
- manifest: `GET /api/manifest/download`
- integration ping: `GET /api/integration/ping`
