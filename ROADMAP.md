# Visual Archive — improvement roadmap

## Product rule

Build one local-first evidence library that can serve WNE Discovery, Story Engine, Timeline, Wiki, Montage Hunter, and Obsidian. Keep the original bytes unchanged. Discovery may run automatically; original downloads and publishing remain separate, explicit approvals. A research topic is not a finding, and an empty dossier is not a populated archive.

## Release 2.8 — Investigation Atlas (this build)

- Launch on an image-led, searchable hierarchy of featured investigations and research lanes.
- Separate featured/editorial priority from evidentiary status.
- Report real per-event asset and candidate counts; label unpopulated dossiers as scaffolds.
- Provide a structured research-lead registry with a question, status, and suggested source record families.
- Mark generated cover art as illustrative, never as archival evidence.
- Keep event/dossier APIs read-only and compatible with the existing loopback service.

**Acceptance:** all featured IDs resolve; no unranked item is labeled Tier 0; Atlas search and filters work; a newly seeded topic reports `research_lead` / `unassessed`; existing records and originals are unchanged; all tests pass.

## Release 2.9 — Approved acquisition queue

- Add real adapter/source capability declarations and per-source limits/timeouts.
- Let a reviewer select up to 50 candidates, inspect direct download URL, rights, source, file type, resolution, and estimated size, then explicitly approve original acquisition.
- Separate discovery, original-download approval, and republication permissions.
- Use resumable, pause/cancel jobs, checksums, retries, storage quotas, and an audit trail. Never bypass access controls or rights restrictions.
- Keep catalog-only sources as links, not pretend they are download connectors.

**Acceptance:** unapproved originals never download; unsupported or restricted sources fail closed; cancel/retry is safe; checksums match; source failures remain visible.

## Release 3.0 — Video evidence vertical slice

- Preserve source video; probe metadata; generate rights-permitted local proxies and keyframes.
- Add optional transcription and timecoded citations; keep transcript assertions linked to the recording and review status.
- Distinguish original recording, transfer, rebroadcast, excerpt, documentary reuse, and recreation.
- Export approved references to Montage Hunter and Timeline without duplicating original media.

**Acceptance:** seek a phrase to a tested timecode, inspect its source, and export a citation package; originals remain unchanged.

## Release 3.1 — Evidence graph and research exports

- Link claims, sources, people, organizations, events, media, legal filings, corrections, and counterevidence.
- Track claim status (`confirmed`, `strongly_supported`, `reported`, `disputed`, `unverified`, `reconstructed`, `unknown`) independently from editorial priority.
- Add repeatable Obsidian exports that do not overwrite human-authored notes.
- Add two-way sync only after conflict resolution, identity, and backup rules are implemented.

## Release 3.2 — Geography and ecosystem integration

- Add camera-position uncertainty, then-and-now pairing, historic map layers, and video viewpoints only when documented.
- Publish stable read-only dossier, asset, timeline, and provenance contracts for Discovery, Story Engine, Timeline, Wiki, and Montage Hunter.
- Add scheduled source checks only for permitted APIs/catalogs; show last checked, changes, and failures.

## Scale and operations

- Keep FastAPI + SQLite + filesystem storage while the workload is single-user/local. Do not introduce PostgreSQL, OpenSearch, Qdrant, or Redis before measured limits justify the migration.
- Back up database, WAL/SHM, originals, derivatives, manifests, and configuration before migration or bulk processing.
- Keep the server bound to `127.0.0.1`; do not expose the development app publicly.
- Release gates: migration/rollback test, rights audit, historical-claim integrity review, accessibility pass, performance budget, full test suite, and live health/capabilities smoke test.
