# To WNE Mission Control v0.9

Register `app-manifests/wne-visual-archive.json`. Local service at `127.0.0.1:18904`. Run `GET /health`, `GET /capabilities`, and `GET /api/atlas` after manually starting Visual Archive 2.8.

`GET /api/atlas` is read-only. It exposes the event hierarchy, actual local coverage counts, and research leads explicitly marked `unassessed`. Generated Atlas cover art is marked illustrative and is not evidence.

The application has **no** automatic Scout Director job receiver or Mission Control control endpoint. Do not treat `/api/collections/scout` as an approved external assignment transport. No service starts or stops automatically.

## Planned approved assignment contract (NOT IMPLEMENTED)
Input: `task_id`, `investigation_id`, `event_id`, `visual_query`, `source_constraints`, `approved`, `limits`.
Output: `asset_ids`, `evidence_ids`, `rights`, `source_urls`, `authenticity_lane`, `metadata_completeness`, `spatial_uncertainty`, `status`, `errors`.

## Integration smoke test
1. Start Windows launcher in application directory.
2. `Invoke-RestMethod http://127.0.0.1:18904/health` -> status ok, app_id wne-visual-archive.
3. `Invoke-RestMethod http://127.0.0.1:18904/capabilities` -> schema wne.capabilities.v1.
4. Query `/api/system/status`, `/api/atlas`, `/api/integrity/provenance?limit=10`, `/api/integrity/duplicates?limit=10`.
5. Confirm no data files modified by GET requests, and that the server is loopback-bound.
6. Test stopping and restarting from the original launch console.
