# WNE Visual Archive — Execution Plan (what to do next, in order)

**Companion to:** `VISUAL-ARCHIVE-REBUILD-PROMPT.md`
**Date:** 2026-11-04
**Service:** `http://127.0.0.1:18904` · health `/health` · deploy `deploy_va.py` · restart `restart_va.ps1`

---

## STATUS UPDATE — 2026-11-04 (Phase 0 and Phase 1 complete)

| Phase | Status |
|---|---|
| **0 — Safety net** | ✅ **DONE.** Git repo in the app dir (3 commits). DB backup + `PRAGMA integrity_check`. `Start-VisualArchive.bat` supervisor with logging + `-Watch` auto-restart (verified: killed the service, back healthy in 12s). Baseline recorded. |
| **1 — Real images, derivatives, QC** | ✅ **DONE.** 104/104 derivatives built, 0 failed, 0 original downloads. Fetch failures 33 → 0. Bytes −55%. QC gate live. Keyset gallery live. |
| 2 — Dedupe + cover integrity | ⬜ Next. Source-identity grouping first (12 LOC↔Commons pairs verified), then `canonical_id` + band-split hash index, then kill the 10.2 MB concept art, then seed 6 JFK collections. |
| 3 — The museum | ⬜ After Phase 2. Dark ground `#0B0D0F`, one accent `#E8563F`, Playfair/Inter/IBM Plex Mono, no rounded media, delete hardcoded palette overrides, fix 3 AA contrast failures, Lighthouse ≥ 95. |
| 4 — Speed + infinite scroll | 🟡 Partial. Keyset gallery + GZip + ETag + TTL cache done. `IntersectionObserver` sentinel, DOM cap, `/api/bootstrap`, cache tiers not yet done. |
| 5 — IA restructure, text UI, Article Finder | ⬜ Not started. `/api/text/search` and `/api/phrase-timeline` still have **zero UI**. Article Finder on 18889 not running. |
| 6 — More archives, coverage dashboard | ⬜ Not started. 5 live APIs → target 11+. |

**Handoff:** `HANDOFF-VISUAL-ARCHIVE.md` (also inside the app repo at `ops/`).
**Live app git log:** `3bd25af` (ops+handoff) → `12887bb` (Phase 1) → `9c16118` (baseline).

### Measured, Phase 1

```
BEFORE   71 images loaded, 33 FAILED    8.72 MB    avg 126 KB/image
AFTER   100 images ready,  0 FAILED    3.89 MB    avg  40 KB/image
TESTS    61 passed / 1 failed   ->   89 passed / 1 skipped / 0 failed
```

---

## Where this actually stands

The rebuild prompt is the *what*. This is the *what order, and how you know it's working.*

I ran a live spike against the running service before writing any of this — fetched 147 live
results from `/api/discover`, pulled the images, hashed them. That spike changed the plan in two
places, both folded into the prompt (W3.5 and the edge cases). **Do not start from the old
assumptions.**

### The spike, in numbers

```
147 results returned by /api/discover (Dealey Plaza, provider=all, limit=60)
 95 fetched OK          52 FAILED  (35% failure rate)
 72 of 95 under 0.5 megapixels
 17 of 95 flagged as near-duplicate at pHash distance <= 6
 ~50 of 147 are Internet Archive video posters at 180x134, 4-9 KB
 ~50 of 147 are Art Institute URLs that return HTTP 403
 ~47 of 147 are real, usable archival photographs
```

Read that last line again. **Of 147 results, roughly 47 are actual photographs.** Half the grid
is 403s, and most of the rest is blurry video posters. That is your "why so many repeated
pictures" and your "why some with horrible quality" — and both are **one bug each**, not a
redesign.

### Also worth knowing

- The service **died mid-session** (no listener on 18904, process gone). I restarted it with
  `restart_va.ps1`; it came back clean at v2.9.0. There is no supervisor, no auto-restart, and
  no log file. **Add one before you start changing code.**
- The ops working files (`va_app_working.py`, `va_index_working.html`) are **SHA-identical** to
  the live files. The deploy pipeline is trustworthy. Keep it that way.
- `SyncRepo/STATUS.md` lists `visual-archive` as **"placeholder / needs registration"**. It is
  not registered. That is a 20-minute task and it is what makes the other nine services able to
  consume you.

---

## THE ORDER

### Phase 0 — Safety net (half a day, do this before touching anything)

Nothing else matters if you lose the current state. There is **no git** in
`M:\WNE\.VISUAL ARCHIVE\...`. There is no branch. There are 12 regex patch scripts that mutate
`index.html` by content.

| # | Task | Why |
|---|---|---|
| 0.1 | `git init` in `M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7\`, commit everything including `data/` | One `git checkout` now replaces a whole rollback plan. **Do this before line one of new code.** |
| 0.2 | Run `BACKUP-DATABASE.bat`. Verify `PRAGMA integrity_check` = ok. Record row counts (67 events / 19 sources / 4 assets / 7 candidates / 46 articles / 53 quotes / 2 claims) | These counts are your regression oracle for the whole rebuild. |
| 0.3 | Add a supervisor: a `.bat` that restarts on crash + writes uvicorn output to `60-LOGS\visual-archive.log` | The service died silently once already. You cannot debug what you cannot see. |
| 0.4 | Snapshot the *current* UI: full-page screenshot of all 13 nav pages in both themes | This is your "before" for the release note. You will want to show the delta. |
| 0.5 | Verify the 62 tests pass **right now**, before any change | If one is already failing, you need to know that it wasn't you. |

**Gate:** `git log` shows a clean baseline; backups exist; tests green; service supervised.

---

### Phase 1 — The 35% failure rate and the empty gallery (2–3 days) — **HIGHEST VALUE**

This is where the visible "wow" comes from, and it is the smallest amount of code in the entire
rebuild.

| # | Task | File | Done when |
|---|---|---|---|
| 1.1 | Write `normalize_preview()` per **W3.5** — one function, all providers | `app.py` | Every provider routes through it |
| 1.2 | Fix AIC IIIF: build URL from `image_id`, request `/full/400,/0/default.jpg`, fall back to the artwork `thumbnail` field, else `preview_url: null` | AIC adapter in `app.py` | AIC 403 rate → 0 |
| 1.3 | Rewrite all Commons URLs to `/thumb/` at 640px | Commons adapter | No `upload.wikimedia.org` original path in any response |
| 1.4 | LOC: `/full/640,/0/default.jpg`, strip the `#h=&w=` fragment | LOC adapter | LOC bytes drop 380 KB → ~40 KB |
| 1.5 | Classify IA results `media_type:"video"`; exclude from photo grids | IA adapter | No 180×134 poster in a photo grid |
| 1.6 | Build the **derivatives table** + a **standalone** `tools/build_derivatives.py` that writes to disk without touching the live DB | new file + migration | Script runs on a DB copy |
| 1.7 | Generate 320/640/1280 WebP + blurhash + dominant colour for the ~47 real photographs; store as rows | `tools/build_derivatives.py` | 47 rows with `qc_state` set |
| 1.8 | Add `qc_state` columns + a QC pass (W5 checks 1–4, 7, 8) | migration + `app.py` | Every derivative has a QC verdict and reasons |
| 1.9 | Serve `/deriv/{id}/{width}.webp` — **mount before `/static`** | `app.py:53` area | Derivative loads |
| 1.10 | Point the gallery at derivatives: `srcset`, `sizes`, `width`, `height`, `loading="lazy"`, blurhash placeholder | `index.html:245` | No `<img src="http...">` anywhere |

**Gate:** fetch-failure rate < 5 %; every rendered image ≥ 400 px wide; 47+ real photographs
visible in the JFK grid; no 403 in the browser network tab; no CLS.

> **This is the phase where the app stops looking like a scaffold.** 47 real archival photographs
> of the assassination, correctly sized, properly labeled, with rights — that is the product.
> Everything after this is refinement.

---

### Phase 2 — Duplicates and cover integrity (2 days)

| # | Task | Done when |
|---|---|---|
| 2.1 | Source-identity grouping: canonical key per record (`loc:item/2014632610`, `commons:File:X.jpg`) so the LOC↔Commons mirror collapses to one card | The 12 verified pairs render as 12 cards, not 24 |
| 2.2 | `imagehash` phash+dhash at derivative-build time; `canonical_id` on the newer row | 17 spike near-dupes are grouped |
| 2.3 | Group UI: best-scoring frame + "N near-duplicates" chip + reveal toggle | Nothing hidden silently |
| 2.4 | Remove `atlasArt` (`index.html:379-390`); server `/api/featured` becomes the only source | One source of truth |
| 2.5 | Delete the 10 concept-art covers **from the code path**; typographic covers where no verified asset exists; kill `va_feature_00001_.png` | Zero concept art in any evidence slot |
| 2.6 | Series grouping: LOC `pnp/<series>/<n>/` and Commons categories → one card, N frames | "View in 2014 of Dealey Plaza" renders once with a 3-frame chip |

**Gate:** in the `Dealey Plaza` query, no two visible cards share an image; zero concept art
rendered; `/api/integrity/summary` reports non-zero `inspected`.

---

### Phase 3 — The museum (2–3 days) — **do this after 1 and 2, not before**

The reason for the order: a beautiful theme over 47 blurry concept-art covers is a **better
scaffold**, and it will read as more polished while being just as empty. Theme first is how you
get a beige museum.

| # | Task | Done when |
|---|---|---|
| 3.1 | Replace both themes with one token system: ground `#0B0D0F`/`#16191D`, one accent `#E8563F`, cream only inside document readers | No hardcoded hex outside `:root` |
| 3.2 | Type: `Playfair Display` display serif / `Inter` UI / `IBM Plex Mono` metadata | Dossier titles read as catalogued records |
| 3.3 | Kill `--radius:12px` on media; hairline rules; full-bleed photography | No rounded media chips |
| 3.4 | Delete `index.html:26-41` and `392-396` hardcoded palette overrides incl. `.atlas-chip.selected{background:#d7c897!important}` | Zero `!important` colours |
| 3.5 | Contrast pass: `.atlas-status` 1.48:1, `.atlas-item p` 2.17:1, `.atlas-foot` 2.32:1 all fail AA | All pass WCAG 2.2 AA |
| 3.6 | `:focus-visible` on every interactive element; `aria-current` on nav | Keyboard path works |
| 3.7 | Lightbox: `role="dialog"`, `aria-modal`, Escape, focus trap, focus restore | Dialog semantics correct |
| 3.8 | One consistent empty state across Gallery / Collections / Atlas / Search | Empty states match |
| 3.9 | Inline SVG icon set, 1.5px stroke, `currentColor` | No emoji glyphs |
| 3.10 | One restrained load reveal (opacity + 8px, 180 ms) | Motion is subtle, not showy |

**Gate:** Lighthouse accessibility ≥ 95; a screenshot of the JFK grid looks like a museum wall,
not a CMS.

---

### Phase 4 — Speed and endless scroll (2–3 days)

| # | Task | Done when |
|---|---|---|
| 4.1 | `/` → ETag + `Cache-Control: no-cache, must-revalidate` (replace `no-store` at `app.py:469`) | Repeat load = 304 |
| 4.2 | `GZipMiddleware` | `/` 97 KB → ~28 KB |
| 4.3 | `/api/atlas`: drop the duplicated `items` array (client only reads `groups`) | 70 KB → ~8 KB gzipped |
| 4.4 | `/api/bootstrap` — one round trip for events + sources + stats + featured | Boot = 1 request |
| 4.5 | `cachetools.TTLCache` + `DATA_VERSION` invalidation on every write | Write → stats fresh in < 1 s |
| 4.6 | `diskcache` for the disk tier | Cache survives restart |
| 4.7 | `requests-cache` on the connectors | Repeat search doesn't re-hit the wire |
| 4.8 | `tenacity` + `pybreaker` per host | One dead archive doesn't cost 1.4 s |
| 4.9 | `/api/discover` returns cached results with `pending:true`, refreshes in background | Warm < 200 ms |
| 4.10 | `/api/gallery` — keyset pagination, `OFFSET` banned, index `(is_test, created_at DESC, id DESC)` | No `OFFSET` in SQL |
| 4.11 | `assets.is_test` boolean; backfill; replace the non-sargable `NOT LIKE '%Test only%'` | Gallery query is sargable |
| 4.12 | `IntersectionObserver` sentinel → append; `content-visibility:auto`; DOM cap 300; **never call `render()` during scroll** | 500-record scroll, no DOM wipe |
| 4.13 | `mwclient` for Commons | Maintained client |

**Gate:** cold load < 1.2 s; route change < 150 ms; batch p95 < 120 ms; LCP < 1.8 s.

---

### Phase 5 — Structure, text, and the other engines (3–4 days)

| # | Task | Done when |
|---|---|---|
| 5.1 | IA restructure: EXHIBIT / ARCHIVE / DOSSIÉ / STUDIO; Archive Map + Authenticity + Spatial become dossier panels | No top-level tab is a view mode |
| 5.2 | All 67 events get the six-collection skeleton | `/api/events/{id}/collections` has one shape everywhere |
| 5.3 | Breadcrumb + back stack | Navigation has hierarchy |
| 5.4 | **Articles & Quotes group in global search** (`/api/text/search` exists, 0 UI refs today) | "Warren Commission" returns articles |
| 5.5 | Documents surface under Dossier → Collection | Renders without console error |
| 5.6 | Phrase-timeline chart (ECharts already vendored) | Year buckets render |
| 5.7 | **Start Article Finder** on port 18889 (`mission_api.py`) and consume it read-only | `/health` answers; no logic duplication |
| 5.8 | Publish the manifest; update `SyncRepo/contracts/visual-archive-manifest-v1.json` | Contract lists every new endpoint |
| 5.9 | Register visual-archive in `SyncRepo/STATUS.md` (currently "placeholder") | Status row is real |
| 5.10 | Recreations isolated in their own labelled lane at every level | Never mixed into evidence grids |

**Gate:** every one of the 67 events exposes collections; search returns articles; Article Finder
answers on 18889; SyncRepo status shows registration.

---

### Phase 6 — More archives, honestly labeled (2–3 days)

| # | Task | Done when |
|---|---|---|
| 6.1 | Get Europeana + Smithsonian API keys → activate both | 7 live APIs |
| 6.2 | Real connectors for NARA Catalog v2, FBI Vault, Sixth Floor eMuseum, UNT Portal | 11 live APIs |
| 6.3 | **Source-coverage dashboard** — the operator asked for this by name | Per-source: connected / key-required / link-only / collections covered |
| 6.4 | Move AIC + Cleveland out of `smart`; keep them behind an explicit "art museums" lane | No Magritte in an evidence grid |
| 6.5 | Wayback recovery wired into ingest | Dead links recover |
| 6.6 | IIIF adopted as the internal derivative contract | LOC/Europeana fit without special-casing |

**Gate:** `/api/discover/providers` shows 12+ `mode:"api"`; the coverage dashboard renders;
no art result appears in an evidence collection without the lane enabled.

---

## Timeline

| Phase | Duration | Cumulative |
|---|---|---|
| 0 — Safety net | 0.5 day | 0.5 |
| 1 — Real images + derivatives | 2–3 days | 3.5 |
| 2 — Dedup + covers | 2 days | 5.5 |
| 3 — The museum | 2–3 days | 8.5 |
| 4 — Speed + scroll | 2–3 days | 11.5 |
| 5 — Structure + text + engines | 3–4 days | 15.5 |
| 6 — Archives | 2–3 days | **~18 days** |

**Phase 1 + Phase 2 alone is ~5 days and converts the app from scaffold to product.** Everything
after that is polish on something real.

---

## The one-sentence version

> Fix the URL normalization and the empty gallery first — 35 % of your images don't even load and
> the other half are 180-pixel video posters — because 47 real archival photographs with correct
> dimensions and rights will do more for "museum feeling" than any amount of theming, and theming
> first just makes the emptiness look intentional.

---

## What I did NOT recommend, and why

- **A bundler (Vite/webpack/React).** 12 ops scripts regex-patch `index.html` by content. A build
  step breaks every one of them and turns every patch into an archaeology exercise. If you want
  one later, use **esbuild** — single binary, zero config.
- **`thumbor` or `imgproxy`.** A second service for 47 images. Do it in-process with Pillow.
  Revisit at 10,000 assets.
- **Meilisearch or Typesense.** SQLite FTS5 is already live and working. Typesense is GPL-3.0 as
  of v31; Meilisearch is MIT plus a BUSL rider.
- **`IQA-PyTorch`.** Pulls torch for one metric. Use scikit-image Laplacian variance first.
- **A migration framework (Alembic).** One SQLite file, four tables. Hand-written migration
  scripts with `PRAGMA integrity_check` are lower risk here.
- **Replacing vanilla JS with React.** The frontend works. It needs a theme, a data layer, and
  virtualization — not a framework. React would cost you the ops pipeline and buy nothing the
  operator asked for.
