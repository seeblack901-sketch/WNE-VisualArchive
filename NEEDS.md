# Needs

## From other WNE services

- **Mission Control** — register `visual-archive` (port 18904); monitor `/health`; approve/defer LAN.
  (Not running at 2026-12-31 check → `/api/integration/peers` reports it unreachable.)
- **Social Media Hunter / X Hunter / Montage Hunter** — post leads to `POST /api/leads/inbound`
  (contract documented in `SOCIAL-MEDIA-INTEGRATION.md`). Currently no live peer.
- **Article Finder** (reachable on 18889) — share article images and extracted text; the peer
  currently advertises a read-only API (`GET /articles`, `/events`, `/capabilities`).
- **Timeline Engine** (reachable on 18764) — consume `/api/export/timeline/{event_id}` or share
  dated events; it exposes `/api/events` (62 events) read-only.
- **Story Engine / Relationship Nexus / Montage Hunter / LIBA** — read exports
  (`/api/export/story-engine/{id}`, `/api/dossiers/{id}`, Nexus tables) — no live peers found yet.

## From the operator

- **Storage**: `N:\vis` is not mounted (2.99 GB archive unavailable). `M:` is nearly full
  (~0.3 GB free). `C:` fluctuates around 20-35 GB free after cleanup. A drive for originals/video is needed.
- **Transcription**: runs on the host with faster-whisper (models cached). Decide whether to bake
  a small model into the image or keep host-side.
- **Video sources**: the 4 clips in `samples/videos/` came from local downloads; provenance of
  each clip is not yet documented beyond its filename — add source URLs before treating them as archive items.
- **Nexus promotion**: decide whether the 230 Nexus events should become Atlas dossiers.
- **LAN exposure**: `lan_config.json` has `lan_mode: true` but LAN auth (`X-WNE-Key`) is not enforced; keep loopback-only until approved.
- **Mission Control**: needs to be started for a live registration test.
