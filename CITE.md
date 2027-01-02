# WNE Cite — evidence-grade citations

**Status: BUILT AND TESTED** (2026-12-31)

Every citable object in the Visual Archive gets a stable citation id and a formatted citation
block; source URLs can be verified with a cite-check; an event can be exported as an Evidence
Pack.  The aim: a citation that is a *verifiable object*, not a dead string.

## Citation ids

`wne:va:<kind>:<id>` where kind is one of:

| kind | object | source |
|---|---|---|
| `p` | gallery photo (crawled / harvested derivative) | `media_derivatives.id` |
| `lp` | local curated pick | sha1(thumb) first 12 hex |
| `v` | video | `videos.id` |
| `k` | video keyframe | `video_keyframes.id` (locator = timecode + seconds) |
| `q` | quote | `quotes.id` (locator = page / timecode / locator) |
| `a` | article / document | `articles.id` (sha256 = text_hash) |
| `c` | claim | `claims.id` |
| `cr` | case record | `case_records.id` |
| `nx` | nexus event | `nexus_events.id` |

## Endpoints

```
GET  /api/cite/{cite_id}                 JSON citation object (unborne formats + verified)
GET  /api/cite/{cite_id}?style=chicago   plain-text format: chicago | mla | apa | wne | credit | permalink
GET  /api/cite/{cite_id}/formats         all formats + verified state
POST /api/cite/{cite_id}/check           cite-check: fetch the source URL (12s timeout), record
                                         status verified | dead | error | no-url, HTTP status, detail
GET  /cite/{cite_id}                     printable HTML citation card
GET  /api/evidence-pack/{event_id}?format=md|json   event Evidence Pack
GET  /api/kpis                           scoreboard (readiness levels, galleries, jobs, checks)
```

Citation object shape (`schema: wne.citation.v1`): id, kind, title, event, source_name,
source_url, rights, license, creator, date, sha256, image_url, locator, notes, permalink,
retrieved, formats {chicago, mla, apa, wne, credit, permalink}, verified {status, checked_at,
http_status, detail}.

## Cite-check

`POST /api/cite/{id}/check` performs a live request to the citation's source URL and stores the
result in `cite_checks` (status `verified`, `dead` for 404/410, `error` otherwise, `no-url` when
there is nothing to fetch; local objects with a sha256 report `verified`).  Stored per cite id:
url, checked_at, status, http_status, detail.  There is no snapshot capture yet (planned).

## Evidence Pack

`GET /api/evidence-pack/{event_id}` renders Markdown (default) or JSON: claims, quotes with
locators, photos with dimensions / rights / licence / source URL / cite id, articles, case
records, videos, rights summary.  Gallery hero has an **Evidence pack ↗** button.

## UI

- Gallery lightbox: **❝ Cite this** → modal with Chicago / MLA / APA / WNE-script / credit line /
  permalink, copy buttons, **Open citation card ↗**, **Run cite-check**.
- Health & Docs: **Scoreboard** panel (events by readiness level — same 11 dimensions as
  `/api/events/{id}/readiness` — gallery photos, documents, quotes, claims, videos, keyframes,
  case records, nexus leads, cite checks, jobs done, live sources).

## Limits

- No automatic Wayback snapshot on cite yet (`snapshot_url` column exists).
- Cite-check verifies reachability (HTTP status), not content equality, for remote URLs.
- Citation id for local picks is derived from the thumbnail URL hash.
