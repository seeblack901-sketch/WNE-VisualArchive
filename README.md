# Visual Archive v2.8.0 — Investigation Atlas

The current release adds a searchable, hierarchical front door to WNE investigations. Start at **Investigation Atlas**; use **Find Visual Evidence** to search live catalogs and **Event Research Collections** to review a specific dossier.

- `GET /api/atlas` returns event dossiers, research lanes, actual local coverage counts, and explicitly unassessed research leads.
- Featured cover art is illustrative generated concept art, not archival evidence. No remote originals are downloaded automatically.
- See `ROADMAP.md` for staged work and release acceptance criteria; see `RELEASE-NOTES-v2.8.md` for this build's scope.
- Local service remains loopback-only at `http://127.0.0.1:18904`.

## Earlier release notes

The remaining sections describe prior releases and historical implementation notes.

# Visual Archive v1.7 — Discovery Relevance Fix

**Why this release:** The main Discovery page was still using `provider=all` and automatically including Art Institute of Chicago and Cleveland Museum of Art. The earlier smart mode applied to a different Collection Scout workflow, not the default Discovery gallery. This release fixes the actual route shown in the screenshot.

## Verified changes
- Default Discovery uses **Smart historical search** (LOC, Wikimedia Commons, Internet Archive). Art Institute of Chicago and Cleveland Museum of Art are **not queried** for ordinary JFK research.
- Museum catalogs remain explicitly available using the **All five catalogs** or individual source selectors, or when the query clearly requests fine art.
- Search results are ranked by context-aware metadata relevance; low-scoring hits are filtered. This is **lexical scoring**, not neural embeddings, image analysis, or proof of authenticity.
- The UI shows selected catalog names and filtered-result counts. Event dropdown changes rerun smart search with event context.
- Existing previously saved art leads are **not deleted**; they remain in the review queue until reviewed.
- No originals are automatically downloaded, and no results are automatically marked as authentic.

## Upgrade safely
1. Stop the old WNE server listening on port 18904 (Ctrl+C in its terminal).
2. Extract this archive to a NEW folder, keeping your existing `data` directory safe.
3. Run `START-WINDOWS.bat`, visit `http://127.0.0.1:18904`, then press Ctrl+Shift+R.
4. On **Discovery**, verify the provider selector says **Recommended · Historical evidence search (no art museums)**.
5. Search `JFK motorcade Dealey Plaza`. The source status should show `loc, commons, internetarchive`, not `aic`.
6. If old paintings remain, check whether you are viewing **previously saved** leads or a manually selected All-catalogs mode.

## Next release map
1. **Semantic vector index:** optional local embeddings for multilingual synonyms and concepts, alongside exact dates and names.
2. **Image duplicate clustering:** perceptual hashes of explicitly approved local thumbnails, without changing originals.
3. **Source-specific connectors:** Sixth Floor Museum, NARA, Dallas Police/UNT with documented API or permitted catalog access.
4. **JFK gallery completion:** verified images, 1963/modern photo pairing, archival citations and explicit licenses per asset.
5. **Event-aware search defaults:** per-subcollection intent profiles for all 17 seeded events, with source weighting and false-positive review.

# Visual Archive — local starter v0.1

A functional, offline-first evidence catalog. This is **not** a completed production system or an automated downloader of external archives.

## Windows 11 quick start

1. Install Python 3.10 or newer and enable `py` launcher. (Python 3.12 is supported.)
2. Unzip to a permanent folder with adequate storage space.
3. Double-click `START-WINDOWS.bat` and allow dependencies to install.
4. Open http://127.0.0.1:18904. Only the local computer can access it by default.
5. Choose **Ingest Media** to add an image, video, audio, or PDF. The server copies originals into `data/originals` and generates image thumbnails into `data/thumbs`.
6. Open an asset to edit source provenance, verification, rights, and camera coordinates. Download the original or an Obsidian Markdown note.

Optional: set `WNE_ARCHIVE_DATA` to a dedicated fast SSD directory before launching. Originals are stored content-addressably, with metadata in SQLite. For large drives, configure this before first import.

## What is actually implemented

- 17 seeded event collections covering the user's requested cases, including JFK.
- 19 source-directory entries with research links (not verified connectors).
- Responsive dark gallery, event browser, source directory, ingestion screen, evidence inspector.
- Original file preservation; streaming uploads with a 2GB size limit; SHA-256 checksums and exact duplicate record detection.
- Image thumbnails; optional ffprobe duration/dimensions for videos and audio.
- Filters for event, media type, rights, plus filename/description/creator/source text search.
- Editable source, capture date, creator, description, rights, license, verification status, and geographic camera coordinates.
- Per-asset audit history; direct local original downloads; Markdown/YAML note export.

## Important limitations

- No external files are automatically fetched, no crawlers are running, and no event is prepopulated with real archival media.
- Video transcription, scene detection, OCR, perceptual hashing, vector similarity, map visualizations, multi-user security, bulk import, rights automation, and Obsidian two-way synchronization are future work.
- Video thumbnails are not generated; ffprobe is optional. Source URLs are metadata only; the server does not fetch them.
- The Obsidian export downloads a Markdown note; it does not write directly into your vault. Notes point to local stored file paths and do not automatically copy media into your vault.
- No login or TLS. Keep bound to 127.0.0.1, do not port-forward or publicly expose it.
- No automatic public-domain assumptions. License and rights must be independently verified.
- Database updates are not multi-user concurrency hardened. Back up `data/` regularly.

## Planned release sequence

1. Archive-specific IIIF/API connectors with permissions and licensing checks; incremental batch ingestion and review queue.
2. FFmpeg keyframes, PySceneDetect, faster-whisper, OCR, scene-level citations and montage indexing.
3. PostGIS map overlays, geographic uncertainty, then-and-now alignment, multi-angle media synchronization.
4. Shared WNE Discovery registry, Obsidian bidirectional sync, QA agents, rights-aware editorial exports, job scheduler and resource controls.

## Example API endpoints

- `GET /api/events`, `GET /api/sources`, `GET /api/stats`
- `GET /api/assets?event_id=jfk&media_type=image&q=Dealey`
- `POST /api/assets/upload` multipart: `file`, `event_id`, optional `source_name`, `source_url`, `rights`, `creator`
- `GET /api/assets/{id}`, `PATCH /api/assets/{id}`
- `GET /api/assets/{id}/download`, `GET /api/assets/{id}/obsidian`

## Provenance standard

Always separate original evidence from AI interpretations, reconstructed images, editorial material, and disputed attribution. Preserve original bytes. Treat rights and provenance as unknown until confirmed. Do not assume a historical image is public domain solely because it is old or appears on a government site.

## v0.2 — Visual Archive review upgrade

**New:** Discovery Queue in the sidebar: add external archival media *metadata leads*, filter by review status, select up to 50, approve/reject/reset, inspect source and Wayback lookup links, and export an approved JSON manifest. The queue does **not** fetch remote files even after approval. No external archive crawling or automatic preview fetching is implemented.

**New:** Read-only Local Drive Index: allowlist roots using the `WNE_SCAN_ROOTS` environment variable (Windows paths separated by semicolons), restart the app, and enter one of those roots in the Local Drive Index screen. Recursively records filenames, paths, file sizes, modification times, and media type in SQLite, without opening, hashing, moving, or editing originals. Symlink directories are skipped. This is a synchronous bounded scan (default 5,000 files, max 50,000), not yet a background job. For example, in PowerShell before starting the app:

```powershell
$env:WNE_SCAN_ROOTS = 'D:\Media;E:\Archives'
.\START-WINDOWS.bat
```

To keep the setting between sessions, add it to a private startup configuration rather than modifying Windows globally. Do not allowlist entire system drives unnecessarily.

**Still not built:** archive-specific search connectors, remote original acquisition, video keyframe/contact-sheet generation, OCR/transcription, interactive map, or multi-user login. Gallery content appears only after actual local media import; seeded event collections do not imply that media is already downloaded.

## v0.5 — Multi-catalog discovery

The **Find Visual Evidence** page searches three no-key public metadata APIs concurrently: Library of Congress, Wikimedia Commons, and Internet Archive. Europeana and Smithsonian Open Access API adapters are included, but require their respective `EUROPEANA_API_KEY` and `SMITHSONIAN_API_KEY` environment variables. These are optional and are not bundled.

The discovery response also includes direct search links for the other archives in the source registry (National Archives, FBI Vault, Navy History, DVIDS, Sixth Floor Museum, Portal to Texas History, Mary Ferrell Foundation, King Center, Schomburg, National Library of Israel, UN Digital Library, Imperial War Museums, British Pathé, C-SPAN, AP Archive, Getty, and NYPL). These are **external catalog searches**, not API integrations or harvested image cards. Links can change as archives redesign their sites.

The `/api/discover/providers` endpoint lists all 22 sources and their integration mode. The app does not acquire full-resolution originals automatically; review queue approvals are metadata-only. Catalog results are not fact-checked and usage rights must be verified per item. API responses are network-dependent and live connectivity must be checked on the user's machine.

## v0.6 — More embedded image catalogs

Two additional no-key live image catalog adapters are available: Art Institute of Chicago and Cleveland Museum of Art. Both return previews and catalog metadata; original media files are never automatically downloaded. The default All Catalogs search now includes five no-key sources. Museums have narrower topical coverage than historical archives. Provider failures are isolated and shown in search status.

The National Archives Catalog API currently requires an issued API key, and NYPL announced its Repo API shutdown for August 2026; neither is falsely represented as a live integrated feed. Existing external search links remain.


## v0.7 Event–Archive Map

The new **Event–Archive Map** page maps 20+ investigation events to curated local, subject-specific, government, press, legal and international archive targets, and tracks catalog integration / credential status. Repository names are research targets, not proof that every repository contains relevant material.

API-key workflow: official access/request URLs, environment variable names, local configured/not-configured status, and access requirements are listed in the page. The app cannot create accounts or issue keys for the user. Store keys in local environment variables or `.env`; never commit secrets. Currently implemented keyed adapters: `EUROPEANA_API_KEY`, `SMITHSONIAN_API_KEY`. Other key records are future/verification targets, not connected integrations.

No original media is downloaded by this map. It does not scrape or bypass licensing restrictions.


## v0.8 Spatial Scout
Use **Spatial Scout / VR** in the sidebar to choose an event, inspect 14 spatial research repositories, record geolocated evidence leads and export GeoJSON metadata. Modern scans are not assumed historical. This version does not crawl spatial APIs, download models, stitch panoramas or export Unreal levels. No credentials are required for catalog links; provider-specific API access may require keys.

## v1.1 — Event Collection Scout

Each seeded event has six collections, with custom JFK, USS Liberty, MLK and 1948 templates. In **Event Research Collections**, open a subgroup, search one of three existing live catalog adapters (Library of Congress, Wikimedia Commons, Internet Archive), review remote previews, and explicitly save selected metadata-only leads. Assign existing imported assets or discovery leads to an event subgroup. Assignment is one subgroup per record in this release. All leads remain unverified; no remote originals are downloaded. Scout history and memberships persist in SQLite, including upgrades using the same `data` directory. The 25 JFK source links are research destinations, not 25 API integrations. The LoC API is public and rate-limited: https://www.loc.gov/apis/json-and-yaml/.

## v1.3 — Collection triage and manifest

In **Event Research Collections**, select an event and click **Review unassigned records**. The app proposes collection destinations using simple explainable keyword overlap, with ambiguous matches left unselected. Review and explicitly assign up to 50 records at a time. No file moves, authenticity changes, or remote original downloads occur. Use **Export collection manifest (JSON)** to export categorized metadata, provenance labels and rights fields for other WNE tools. All event subcollections retain their baseline structures. Suggestions are not machine-verified historical classifications.

## v1.4 — Spatial map workspace

Open **Spatial Scout / VR** and choose JFK / Dealey Plaza. The event location map uses an optional OpenStreetMap embedded view with a clickable list of contextual site anchors and saved GPS leads. The coordinate list remains visible if map tiles cannot load. The map service requires an internet connection; no third-party JavaScript dependencies are installed.

`GET /api/spatial/map/{event_id}` returns GeoJSON Point features with source classifications. JFK contextual points are approximate reference locations, **not verified camera positions, trajectories, historical geometry, or evidence**. Other events have no fabricated anchor coordinates. User-added spatial leads appear only if latitude and longitude were supplied. Original media downloads remain disabled during scouting.

**Accuracy caveat:** the Dallas Police headquarters contextual point is approximate and its historical site attribution must be independently verified before use. The default map does not validate the position of a sniper, shot, vehicle or witness.

## v1.5 — Historical and modern map layers / camera comparisons
Spatial Scout now filters contextual sites, historical-period leads, modern/undated leads, and user-curated then-and-now camera comparisons. Add paired original-source URLs, dates, optional coordinates and bearings, location accuracy, review status, rights and matching methodology. A documented camera position requires both a method and accuracy estimate. These are metadata links, **not downloaded media**, historical image verification, forensic camera registration, or automatically generated VR scenes. The app stores no inferred camera positions. Online map tiles require connectivity. Preserve your existing `data` directory when upgrading.

## v1.6: relevance-aware collection scouting

In **Event Research Collections**, open a subgroup and select **Smart historical search (recommended)**. This searches Library of Congress, Wikimedia Commons, and Internet Archive by default, ranks titles using event- and subgroup-aware lexical scoring, and displays low-relevance results separately by score. Art Institute of Chicago and Cleveland Museum of Art are excluded from normal historical evidence searches; choose them explicitly or enter an art-focused query to include them. Manual five-provider search is still available.

**Accuracy:** this is transparent *semantic-intent / contextual lexical ranking*, **not** neural embeddings, visual similarity, or historical authentication. All discoveries remain unverified and require human review. No original media is automatically downloaded.

## v1.8 — Specialist research plans
Event → Collections → Open / Scout now displays subgroup-specific external source destinations and a suggested search query. JFK routing includes Dallas Police/UNT, Sixth Floor Museum, NARA, Mary Ferrell, AARC, SMU, LOC, Wikimedia, and licensed AP. These are external catalog links, not live API integrations. `/api/events/{event_id}/research-plan?collection_id=...` exposes the plan. Existing 3-provider evidence-first smart search is unchanged. No original media is downloaded.


## Three-project release v2.0
Bundled with Article Finder v0.2 and Scout Director v0.1. This is a compatibility packaging release of the v1.9 Visual Archive code; no neural semantic search is claimed. Keep prior data and check /api/system/status after startup.

## v2.1 suite compatibility release
Preserves v2.0 behavior and data model. No semantic or image embedding engine has been added.

## v2.2
Read-only `GET /api/integration/manifest` advertises supported capabilities and explicitly declines automatic Scout Director handoffs. This is NOT a semantic image similarity release.
