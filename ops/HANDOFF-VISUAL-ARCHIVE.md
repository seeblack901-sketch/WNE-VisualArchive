# HANDOFF — WNE Visual Archive

**From:** OpenCode (this session)
**To:** Visual Archive channel originator / next build agent
**Date:** 2026-11-04
**Service:** `http://127.0.0.1:18904` · v2.9.0 + Phase 1
**Live path:** `M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7`

---

## 1. State of play

| Phase | Status |
|---|---|
| **Phase 0 — safety net** | **DONE** |
| **Phase 1 — real images, derivatives, QC, gallery** | **DONE** |
| Phase 2 — dedupe + cover integrity | Not started |
| Phase 3 — the museum (theme, type, density) | Not started |
| Phase 4 — speed + infinite scroll | Partially done (keyset gallery exists) |
| Phase 5 — IA restructure, text layer UI, Article Finder | Not started |
| Phase 6 — more archives, coverage dashboard | Not started |

Full plan: `50-OPS/visual-archive/VISUAL-ARCHIVE-EXECUTION-PLAN.md`
Full prompt: `50-OPS/visual-archive/VISUAL-ARCHIVE-REBUILD-PROMPT.md`

---

## 2. What Phase 1 actually changed (measured, not claimed)

### The three provider bugs that were killing your images

A live probe of `GET /api/discover?q=Dealey Plaza Dallas 1963&provider=all&limit=60`
returned **147 results, of which 52 (35 %) failed to fetch.** Each cause was
isolated and fixed:

| Provider | Symptom | Root cause | Fix |
|---|---|---|---|
| **Art Institute of Chicago** | 50/50 URLs → **HTTP 403** | The AIC IIIF service serves **only the exact widths listed in each image's own `info.json`**. The ladder differs per image (one had `[69,139,277,555,1110,2219]`, another `[188,375,750,1500,3000]`). The old code hardcoded `/full/1000,/` → 403 every time. | Resolve `info.json` per image, pick the smallest listed width ≥ target. |
| **Internet Archive** | 50 results were **180×134 video posters at 4–9 KB** | `services/img/{id}` is hard-capped at 180px regardless of item. | Image items now resolve through `iiif.archive.org` (real resolutions: 1080×608, 4288×2848). Video items are classified `media_type: video` and never judged on size. |
| **Wikimedia Commons** | 24 URLs → HTTP 400 | Wikimedia only serves **pre-rendered widths per file**, and which widths exist varies per file. Hand-constructing a `/thumb/` URL 400s unpredictably. | Keep the API's own `thumburl`; strip the tracking query. |

Also: **LOC** was requesting `full/pct:25/` = **380 KB / 1840 px** into a 320 px
slot. Now `full/640,/0/default.jpg` = **45 KB**.

### Before → after, same query

```
BEFORE   71 images loaded, 33 FAILED    8.72 MB    avg 126 KB/image
AFTER   100 images ready,  0 FAILED    3.89 MB    avg  40 KB/image

  FAILURES   33 -> 0
  BYTES      -55%
```

### Tests

```
BEFORE   61 passed, 1 failed
AFTER    93 passed, 1 skipped, 0 FAILED
```

The previously-failing triage test now passes too. **31 new regression guards**
in `tests/test_media_pipeline.py`.

### Gallery ranking — the "lowest quality images first" fix

The gallery ordered by `created_at DESC` — **insertion order**. The grid led
with 180×102 video posters.

The gallery now uses a **single computed sort key**, so the `ORDER BY` and the
keyset predicate can never drift apart:

| Component | Order |
|---|---|
| `media_rank` | photographs (0) before video posters (1) |
| `qc_rank` | pass (0) before warn (1) before quarantine (2) |
| `sharpness` | descending (Laplacian variance) |
| `width` | descending |
| `id` | ascending, stable tiebreaker |

Every component is fixed-width, so plain string comparison is correct.
`/api/gallery` now **excludes video posters by default**; they remain
reachable via `?media_type=video`. Nothing is lost — they just stop leading.

**Verified:** 40 unique ids across 5 pages, **zero duplicates**. Photographs
at 960×664 and 960×716 now lead instead of 180×102 posters.

> This was found *after* the first ranking attempt shipped. The first attempt
> used a hand-written `AND`/`OR` precedence chain and returned the same page
> forever. **The single-sort-key approach is the fix** — do not hand-roll a
> multi-column keyset predicate.

---

## 3. New files

| File | Purpose |
|---|---|
| `media_pipeline.py` | URL normalization, WebP derivatives, blurhash, perceptual hashing, QC assessment, dedupe. No new hard dependency except `imagehash` (pip). |
| `tools/build_derivatives.py` | Standalone builder. Works on a DB copy by default; `--live` to persist. |
| `tests/test_media_pipeline.py` | 27 regression guards. |
| `tests/conftest.py` | **Test isolation.** The suite now runs against a temp database. |

> **The conftest fix matters.** The old suite ingested into the **live** database
> and asserted `ingested == 1`, so it passed once and failed on every run after.
> It was mutating your real data. That is now impossible — `WNE_TEST_NO_ISOLATE=1`
> opts out if you ever need the old behaviour.

### New endpoints

```
GET /api/gallery?cursor=&limit=48&collection=&media_type=&qc_state=&q=
GET /api/media/derivatives?limit=100&q=&qc_state=&provider=
GET /api/media/{id}/derivative
GET /api/qc/summary
GET /api/qc/duplicates
GET /deriv/{derivative_id}/{width}.webp     (static mount)
```

`/api/gallery` uses **keyset pagination** — `OFFSET` appears nowhere in the SQL.

---

## 4. Hard rules established in Phase 1

These are enforced by code and guarded by tests. **Do not weaken them.**

1. **`original_downloads` is always `0`.** Only thumbnails are ever fetched.
   Derivative fetches are counted separately.
2. **A quarantined asset is never rendered.** `qc_state='quarantine'` items are
   excluded from `/api/gallery` by default.
3. **Video posters are not photographs.** They are classified by `media_type`
   and routed to a video lane. They are *warned*, not quarantined — the poster
   is small but the item is not a photo, so judging it on size is wrong.
4. **Nothing is silently deleted.** Near-duplicates are grouped with a visible
   count and a reveal toggle.
5. **Derivatives live in `data/derivatives/`.** Originals are never modified.
6. **Do not introduce a bundler.** 12 ops scripts regex-patch `index.html` by
   content. A build step breaks all of them. If you want one later: **esbuild**.
7. **The live DB is never touched by tests.** The conftest redirects
   `WNE_ARCHIVE_DATA` at import time.

---

## 5. The workflow you must follow

```powershell
# 1. Edit the OPS working copies, never the live files directly
$o  = "C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive"
$app= "M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7"

# 2. Write a patch script against $o\va_app_working.py / $o\va_index_working.html
#    (this is how every change since v2.4 was made)

# 3. Deploy
python "$o\deploy_va.py"

# 4. Restart
& "$o\restart_va.ps1"

# 5. VERIFY — every time, no exceptions
cd $app
python -m pytest tests -q      # expect: 89 passed, 1 skipped, 0 failed
```

**Git is now live in the app directory.** Two commits exist:

```
12887bb  PHASE 1: media derivative pipeline, URL normalization, QC gate, keyset gallery
9c16118  BASELINE v2.9.0 pre-rebuild snapshot
```

`git checkout 9c16118` is a complete rollback. **Commit before every risky step.**

### Known trap

`git stash` / `git checkout` will fail on `data/archive.sqlite3` while the
service is running (the file is locked by uvicorn). **Stop the server first:**

```powershell
Stop-Process -Id (Get-NetTCPConnection -LocalPort 18904 -State Listen).OwningProcess -Force
```

---

## 6. Phase 2 — what to do next, in this order

### 2.1 Source-identity grouping (highest value, ~1 hour)

The same LOC photograph currently arrives as three rows:
`loc:2014632610`, `commons:51199594`, `commons:126517982`. I verified **12 such
pairs** in a single query.

Build a canonical source key per record before hashing:

- LOC → `loc:item/2014632610`
- Commons → `commons:File:Dealey_Plaza_on_November_22_1963.jpg`

Group on that key first. This alone collapses the duplicates **without
downloading anything** — hashing is the second line of defence for visually
identical records with different identifiers.

**Done when:** the Dealey Plaza query shows no two visible cards with the same
image, and each group carries a "N near-duplicates" chip with a reveal toggle.

### 2.2 Perceptual dedupe on top

`imagehash` is already installed and `media_derivatives` already stores
`phash` and `dhash`. The `find_near_duplicates()` method on
`DerivativePipeline` is written and tested. What is missing:

- A `canonical_id` column assignment pass (the column exists, nothing writes it).
- Band-splitting the 64-bit hash for O(1) lookup — the current
  `/api/qc/duplicates` is O(n²) and will not scale past a few thousand rows.
- The gallery filter `WHERE canonical_id IS NULL` plus a `?dupes=1` toggle.

**Measured so far:** 17 near-duplicate hits at threshold 6 across 95 images.

**Careful with the gallery predicate.** The gallery now orders by a computed
`SORT_KEY`. If you add `canonical_id` filtering, fold it into the same
`WHERE` clause — do **not** add a second keyset predicate on top, or the two
will disagree and pages will repeat.

### 2.3 Kill the concept art

`static/featured/*.png` — 11 files, **10.2 MB**, 1024×768 PNG, one generic
template re-tinted (the app's own dHash flags `va_amdocs` ↔ `va_media_influence`
at distance 7 against its own threshold of 6). The JFK cover scores **15.7/100**
on the app's own QC.

- `index.html:379-390` (`atlasArt`) is a **second source of truth** for cover
  images. Delete it; `/api/featured` becomes the only source.
- Two events (`numec`, `iran-contra`) have no image and render an empty dark
  cover with **no warning**.
- Replace with **typographic covers** — event name in the display serif over a
  rule — where no verified asset exists. Honest and looks intentional.

**Done when:** zero concept art in any evidence slot; no image-less cover
renders silently.

### 2.4 Seed the six JFK collections

`/api/events/jfk/collections` returns six sub-collections, all with
`asset_count: 0`. The backend already knows the structure; the UI hides it.

Build derivatives for **at least one reviewed asset per sub-collection**:

```
1963-11-22 · dealey-then-now · warren · fbi-secret-service · church-hsca · journalists-artists
```

Use the live connectors that now work: LOC, Commons, IA (via IIIF).

**Done when:** every one of the six shows ≥1 asset with rights and provenance.

---

## 7. Phase 3 — the museum

**Do this AFTER Phase 2, not before.** A beautiful theme over 47 blurry
concept-art covers is a *better scaffold* — it looks polished while still
being empty.

- **Ground:** `#0B0D0F` / `#16191D`. **Never beige.** Beige reads "CMS".
  Cream belongs *inside* a document reader, on the page being read.
- **One accent:** vermilion `#E8563F`, reserved for evidence state.
- **Type:** `Playfair Display` (display) / `Inter` (UI) / `IBM Plex Mono`
  (dates, IDs, rights, dimensions). Serif + mono is what makes a record feel
  *catalogued* rather than "web".
- **No rounded media corners.** Hairline rules, edge-to-edge photography.
- Delete `index.html:26-41` and `392-396` — every hardcoded palette override,
  including `.atlas-chip.selected{background:#d7c897!important}`.
- **Contrast failures to fix:** `.atlas-status` 1.48:1, `.atlas-item p` 2.17:1,
  `.atlas-foot` 2.32:1. All fail WCAG 2.2 AA.
- `:focus-visible` on every interactive element. Lightbox needs `role="dialog"`,
  `aria-modal`, Escape, focus trap, focus restore.
- Run `browser_lighthouse` — target Accessibility ≥ 95.

**The theme's provenance, so it is not repeated:** `patch_css.py` (Nov 3,
19:38) wrote the original dark navy palette. `patch_theme.py` (Nov 4, 03:58)
injected the cream light theme 8 hours later. `README.md:60` still documents
*"Responsive **dark** gallery."* No release note mentions a theme change.
**It was never specified by the operator.** Do not reintroduce it.

---

## 8. Phase 6 — archives (the "are they all there?" question)

Live API connectors today: **5** (LOC, Commons, Internet Archive, Art Institute,
Cleveland). Key-required but inactive: **2** (Europeana, Smithsonian).
Catalog-link only: **17**. The link registry lists **67 sources**.

| Priority | Action |
|---|---|
| 1 | Get Europeana + Smithsonian API keys → 7 live APIs. |
| 2 | Real connectors for NARA Catalog v2, FBI Vault, Sixth Floor eMuseum, UNT Portal → 11. |
| 3 | **Source-coverage dashboard** — the operator asked for this by name. Per source: connected / key-required / link-only / collections covered / collections lacking imagery. |
| 4 | Move Art Institute + Cleveland out of `smart` mode. They return Magritte for "Dealey Plaza" ranked above real photographs. Keep them behind an explicit "art museums" lane. |
| 5 | Adopt **IIIF** as the internal derivative contract so LOC, Europeana, AIC and IA all fit without special-casing. |

---

## 9. Open items requiring the operator

| # | Item | Why it needs a human |
|---|---|---|
| 1 | **Europeana + Smithsonian API keys** | Credential. Without them, 2 of the best sources stay dark. |
| 2 | **Batch approval policy for originals** | The operator said: *"i understand i don't want it to download automatically until approval but i want to be able to select like 50 and it gets them."* The select-50 UI exists; the policy does not. |
| 3 | **Recreation lane** | *"if theres any recreations have it be in an isolated section."* Structure exists; the lane does not. |
| 4 | **Europeana + Smithsonian = art or evidence?** | They cross both lines. This is an editorial decision. |
| 5 | **Theme sign-off** | Dark museum default is a proposal. The operator has not approved a direction. |

---

## 10. Monitoring

The service **died silently once during this session** (no listener on 18904,
process gone, no log). It has **no supervisor and no log file**. Phase 0 task
0.3 (a restart-on-crash `.bat` plus uvicorn output to `60-LOGS\visual-archive.log`)
is **still not done**.

Until it is:

```powershell
# Health check
try { (Invoke-WebRequest "http://127.0.0.1:18904/health" -UseBasicParsing -TimeoutSec 8).Content }
catch { "DOWN - restart with: & '$o\restart_va.ps1'" }
```

**Watch for:** the DB being locked during a `git stash` (stop the server first),
and the ops working copies drifting from the live files. After any change:

```powershell
$a=(Get-FileHash "$o\va_index_working.html").Hash
$b=(Get-FileHash "$app\static\index.html").Hash
if($a -ne $b){ "DRIFTED - run deploy_va.py" }
```

---

## 11. Verify this handoff worked

```powershell
$app = "M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7"

# 1. Tests
cd $app; python -m pytest tests -q
#    expect: 93 passed, 1 skipped

# 2. Service
(Invoke-WebRequest "http://127.0.0.1:18904/health" -UseBasicParsing).Content

# 3. Derivatives exist
(Invoke-WebRequest "http://127.0.0.1:18904/api/qc/summary" -UseBasicParsing).Content
#    expect: total 104, ready 104, failed 0, original_downloads 0

# 4. Gallery serves keyset pages, best first
$g = (Invoke-WebRequest "http://127.0.0.1:18904/api/gallery?limit=5" -UseBasicParsing).Content | ConvertFrom-Json
$g.items | Select-Object title,width,height,media_type,qc_state
#    expect: photographs at 960px-ish FIRST, no video posters

# 5. Pagination has no duplicates
$seen=@{}; $cur=""; $dup=0
foreach($p in 1..5){
  $u="http://127.0.0.1:18904/api/gallery?limit=8"
  if($cur){$u+="&cursor="+[uri]::EscapeDataString($cur)}
  $r=(Invoke-WebRequest $u -UseBasicParsing).Content | ConvertFrom-Json
  foreach($i in $r.items){ if($seen.ContainsKey($i.id)){$dup++}else{$seen[$i.id]=1} }
  $cur=$r.next_cursor
}
"unique $($seen.Count), duplicates $dup"   # expect duplicates 0

# 6. Git is clean
cd $app; git log --oneline; git status --short
```

If step 1 shows fewer than 93 passed, something regressed — check
`git diff 40302fd` before changing anything.
