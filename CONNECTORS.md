# Connectors

What the Visual Archive can reach, what it only links to, and what it never does automatically.
**Rule:** discovery is metadata-only. Originals are never auto-downloaded. Rights are never
upgraded; a licence string is recorded only when the source states one.

## Live discovery adapters (2026-12-31)

| Provider id | Name | What it returns | Notes |
|---|---|---|---|
| `loc` | Library of Congress | `/photos/` results (image_url list); falls back to Prints & Photographs on error/empty | some queries make `/photos/` return HTTP 500 → fallback handles it |
| `locpictures` | LOC Prints & Photographs | `loc.gov/pictures/search/` items with full image URL | skips "not digitized" placeholders |
| `commons` | Wikimedia Commons | file search (`generator=search`, `filetype:bitmap`) | anonymous search is rate-limited; on 429/"too busy" or zero hits it falls back to the event's curated categories |
| `openverse` | Openverse (Creative Commons) | CC-licensed images aggregated from Flickr, museums, etc. | licence string built from `license` + version + source |
| `flickr` | Flickr public feed | recent public uploads by tag (small preview) | included in **All live catalogs**, not in Recommended (smart) |
| `internetarchive` | Internet Archive | advancedsearch items (images + movies) | — |
| `smithsonian` | Smithsonian Open Access | records that have online media | uses `SMITHSONIAN_API_KEY` or the rate-limited `DEMO_KEY` |
| `aic` | Art Institute of Chicago | artworks | art museums only in `all` or when the query has art terms |
| `cleveland` | Cleveland Museum of Art | artworks | same |
| `europeana` | Europeana | records | needs `EUROPEANA_API_KEY` (inactive without it) |

**Recommended (smart) mode** searches `loc`, `locpictures`, `commons`, `internetarchive`,
`openverse` (plus `aic`/`cleveland` when the query has art terms or `include_art`), then applies
the contextual lexical relevance filter (`min_score`). **All live catalogs** (`provider=all`)
searches every active provider including `flickr`, `smithsonian` and the art museums.
`GET /api/discover/providers` lists every catalog with `active` / `configured` flags.

`GET /api/discover` also reports `provider_status` per provider, `partial`, `errors`,
`catalog_links` and `excluded_low_relevance`. `GET /api/providers/health` and
`GET /api/link-registry` (66 entries with health classes and a retired ledger) describe the full
source registry (`link_registry.json`).

## Wikimedia Commons categories and harvesting

Commons' anonymous search (`generator=search`) is frequently throttled (`429` / `cirrussearch-too-busy-error`,
sometimes with HTTP 200 and an `error` field). Category membership via `generator=categorymembers`
is reliable. `commons_categories.json` maps events to Commons categories verified against the
`categoryinfo` API (2026-12-31):

| Event | Verified categories |
|---|---|
| jfk | Assassination of John F. Kennedy · Dealey Plaza · Texas School Book Depository · Lee Harvey Oswald · Zapruder film · Jack Ruby · John F. Kennedy |
| uss-liberty | USS Liberty incident (1967) · USS Liberty (AGTR-5) |
| mlk | Assassination of Martin Luther King, Jr. · Martin Luther King, Jr. |
| rfk | Assassination of Robert F. Kennedy · Robert F. Kennedy |
| watergate | Watergate scandal · Watergate complex |
| israel-1948 | 1948 Arab-Israeli War · Nakba |
| gwot | September 11 attacks · Al-Qaeda · War in Afghanistan (2001–2021) |
| iran-contra / meyer-lansky / pollard / aipac-campaign / uss-cole / oklahoma-city / john-gunther-dean | one or two each (see file) |

Endpoints:

- `GET /api/commons/categories?event_id=` — curated categories for the event.
- `GET /api/commons/category?title=Category:...&limit=24` — files with thumbnail (1280 px),
  licence, artist, date from `imageinfo`/`extmetadata`.
- `POST /api/commons/harvest` `{event_id, category, limit<=30}` (`run_now=1`) — job `commons_harvest`
  downloads the category thumbnail (≤1280 px, never the original), builds derivatives through the
  same `media_pipeline` QC gate and near-duplicate check as the crawler, runs
  `media_pipeline.curate_candidate()` (rejects documents, page scans, tiny/badly framed/soft images,
  modern snapshots, duplicates) and only counts `gallery_state='pick'` items as accepted. Licence
  string is stored in `license` and `rights`.

## Crawler (gallery derivatives)

`build/crawl_gallery.py` + `build/crawl_seeds.json` + `media_pipeline.py`:

- asks the running app's `/api/discover` for candidates;
- requires a title match against per-event subject vocabulary (relevance gate);
- fetches thumbnail/preview only (1280 px tier), never the original scan;
- runs the QC gate (`assess_quality`), perceptual duplicate collapse (Hamming ≤ 6) and self-exclusion;
- writes WebP derivatives to `data/derivatives/<derivative_id>/{320,640,1280}.webp` and records
  them in `media_derivatives` / `media_derivative_files`.

A first pass without a relevance gate was purged (131 keyword-noise derivatives removed).

## Catalogue links only (not live adapters)

NARA, FBI Vault, Navy, DVIDS, Sixth Floor Museum, Portal to Texas, Ferrell, King Center,
Schomburg, NLI, UN Library, IWM, British Pathé, C-SPAN, AP Archive, Getty, NYPL, Europeana
(needs key), Texas State Library, SMU, Digital Commonwealth, Flickr Commons, CyArk, and others —
stored as links with access notes in `link_registry.json` (66 entries). They appear as
`catalog_links` in discovery. The JFK source guide (`GET /api/jfk/source-guide`) lists the 14 JFK
specialist sources and marks which are live.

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

1. Discovery connector: add a `search_*` function in `connectors.py` returning
   `(entries, has_more)` in the shared entry shape, register the id in `CATALOGS`, `LIVE_PROVIDERS`
   (and `SMART_PROVIDERS` if it should be in Recommended), and add a branch in `search_provider`.
2. Keep to metadata + preview URLs only; never download originals automatically.
3. Record rights exactly as the source states them; default `unknown`.
4. Add a parser test with a captured payload fixture (`tests/test_connectors.py`); live tests are
   not run in the suite.
5. Update this document and `link_registry.json`.
