# Social Media Hunter Integration

**Status:** inbound contract **BUILT AND TESTED**; the Social Media Hunter service itself is **NOT STARTED**
(external to this repository). Inbound leads land in the existing review queue (`candidates`).

## Contract

`POST /api/leads/inbound` — schema described by `GET /api/leads/routing`
(`wne.lead-routing.v1`). Source contract file: `SyncRepo/contracts/lead-ingestion-v1.json`.

Request body (`InboundBatch`):

```json
{
  "source": "social-media-hunter",
  "event_id": "jfk",
  "requester": "agent-name",
  "items": [
    {
      "title": "Post text (max 400 chars)",
      "source_url": "https://x.com/user/status/1234567890",
      "preview_url": "https://pbs.twimg.com/media/...",
      "media_type": "image",
      "creator": "@user",
      "captured_at": "2026-12-30T00:00:00Z",
      "rights": "unknown",
      "license": "",
      "notes": "free text; put HH:MM:SS timecodes here for video",
      "duration_s": 42.0,
      "transcript": "optional excerpt"
    }
  ]
}
```

Sources accepted: `social-media-hunter`, `x-hunter`, `montage-hunter`, `scout-director`,
`article-intelligence`. Media types per source: image/video/document for the social hunters;
video/image for montage-hunter; image/video/audio/document for scout-director; document only
for article-intelligence.

## Rules enforced by the endpoint

- **Metadata only.** Nothing is downloaded. `original_downloads: 0` is returned in every response.
- `source_url` must be an http(s) URL without embedded credentials.
- `event_id` must be a known event (400 otherwise).
- `rights` defaults to `unknown` and is stored exactly as supplied — never upgraded.
- Deduplication: a row with the same `(event_id, source_url)` is not inserted again; the response
  reports `existing` and returns the existing candidate id.
- Batch limit 50 items; max 400 chars title.
- Each new item becomes a `candidates` row with `status='discovered'`, `source_name` = source id.
  Items then go through the normal review queue (`/api/candidates`, `/api/candidates/decision`).

Response: `{source, event_id, saved, existing, rejected, candidate_ids, original_downloads, note}`.

## Test performed (2026-12-31)

`tests/test_ext_api.py::test_inbound_social_lead_saved_and_deduplicated` and the live API:

- first POST of a 1-item batch → `saved: 1, existing: 0, rejected: 0`
- identical second POST → `saved: 0, existing: 1`
- candidate row preserved: title, `source_url` (x.com status URL), `preview_url`, creator,
  captured_at, `rights: unknown`, `status: discovered`, `source_name: social-media-hunter`
- unknown source → 400; media type not accepted by the source → 400

## What is not built yet

- The Social Media Hunter / X Hunter / Montage Hunter services themselves (separate projects).
- A dedicated social-leads workspace page; leads currently appear in Review Queue / API.
- Update/edit events for a lead after capture (re-posting the same URL counts as duplicate).
- Automatic capture of post text or media snapshots (out of scope: metadata only by design).
