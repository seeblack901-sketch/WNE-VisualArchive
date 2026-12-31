# Connectors

What the Visual Archive can reach, what it only links to, and what it never does automatically.
**Rule:** discovery is metadata-only. Originals are never auto-downloaded. Rights are never
upgraded.

## Live discovery adapters

| Adapter | Endpoint | What it returns | Status |
|---|---|---|---|
| Library of Congress | `/api/discover?provider=loc` | catalogue metadata + preview URL | BUILT AND TESTED |
| Wikimedia Commons | `/api/discover?provider=commons` | file metadata + preview URL + licence string | BUILT AND TESTED |
| Internet Archive | `/api/discover?provider=internetarchive` | item metadata + preview URL | BUILT AND TESTED |

`GET /api/discover` also reports `provider_status`, `catalog_links` and relevance-filtered results.
`GET /api/providers/health` and `GET /api/link-registry` (66 entries with health classes and a
retired ledger) describe the full source registry (`link_registry.json`).

## Catalogue links only (not live adapters)

NARA, FBI Vault, Navy, DVIDS, Sixth Floor Museum, Portal to Texas, Ferrell, King Center,
Schomburg, NLI, UN Library, IWM, British Pathé, C-SPAN, AP Archive, Getty, Smithsonian, NYPL,
Europeana, AIC, Cleveland — stored as links with access notes. The JFK source guide
(`GET /api/jfk/source-guide`) lists the 14 JFK specialist sources and marks which two are live.

## Crawler (gallery derivatives)

`build/crawl_gallery.py` + `build/crawl_seeds.json` + `media_pipeline.py`:

- asks the running app's `/api/discover` for candidates;
- requires a title match against per-event subject vocabulary (relevance gate);
- fetches thumbnail/preview only (1280 px tier), never the original scan;
- runs the QC gate (`assess_quality`: edge ≥ 400, ≥ 0.18 MP, aspect 0.25–4.0, ≤ 400 KB,
  sharpness ≥ 8), perceptual duplicate collapse (Hamming ≤ 6) and self-exclusion;
- writes WebP derivatives to `data/derivatives/<derivative_id>/{320,640,1280}.webp` and records
  them in `media_derivatives` / `media_derivative_files`.

A first pass without a relevance gate was purged (131 keyword-noise derivatives removed).

## Text corpus connectors

- `build/ingest_warren.py` — 14 Warren Commission Hearings volumes from Project Gutenberg via
  the Internet Archive (identifiers `warrencommission44001gut` … `57111gut`, `56190gut`),
  public domain (US Government work). Ingested as `articles` rows with `rights_status=public-domain`,
  `authenticity_lane=archive`, indexed in `articles_fts`. Re-runnable: existing `text_hash` skipped.
- `POST /api/text/ingest` — generic article/quote ingest.
- `POST /api/text/claims` — claim records with sources.
- `GET /api/wayback/recover` — Wayback lookup for dead links.

## Inbound lead contracts (other WNE services → Visual Archive)

`POST /api/leads/inbound` accepts batches from `social-media-hunter`, `x-hunter`,
`montage-hunter`, `scout-director`, `article-intelligence`. `GET /api/leads/routing` documents
the accepted media types and rules. See `SOCIAL-MEDIA-INTEGRATION.md`.

## WNE peers (read-only probes)

`GET /api/integration/peers` probes `peers.json` entries (health + capabilities). Inside Docker a
`127.0.0.1` URL falls back to `host.docker.internal` if direct connection is refused.

| Peer | URL | Live 2026-12-31 | Version |
|---|---|---|---|
| WNE Timeline Engine | http://127.0.0.1:18764 | reachable | 2.3 (62 events) |
| WNE Article Finder API | http://127.0.0.1:18889 | reachable | 2.0 (local-read-only) |
| WNE Mission Control | http://127.0.0.1:18888 | unreachable (not running) | — |

## Export contracts (Visual Archive → other WNE services)

`GET /api/export/dossier/{event_id}`, `/api/export/timeline/{event_id}`,
`/api/export/story-engine/{event_id}`, `GET /api/dossiers/{event_id}`, `GET /api/manifest/download`.
Read-only JSON; no peer writes to Visual Archive yet.

## Adding a connector

1. Discovery connector: add a provider function to the discovery layer, wire it into
   `/api/discover`, register the source in `link_registry.json` and `event_sources.json`.
2. Keep to metadata + preview URLs only; never download originals automatically.
3. Record rights exactly as the source states them; default `unknown`.
4. Add a test with a captured response fixture; live tests are not run in the suite.
