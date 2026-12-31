# Needs

## From other WNE services

- **Mission Control** — register `visual-archive` (port 18904); monitor `/health`; approve/defer LAN.
- **Social Media Hunter** — post public posts, media URLs, metadata and snapshots to
  `POST /api/leads/inbound` (see `GET /api/leads/routing` and `aws` contract docs).
- **Article Finder** — send article images and extracted text; share the `articles` schema.
- **Story Engine** — read `/api/export/story-engine/{event_id}` and dossiers.
- **Timeline Engine** — read `/api/export/timeline/{event_id}`.
- **Relationship Nexus** — sync `nexus_nodes` and `nexus_edges` (currently imported from the workbook seed).
- **Montage Hunter** — video keyframe/scene exchange (not built here yet).

## From the operator

- Storage: `M:` has ~0.4 GB free, `N:` (the old 12 TB drive with `N:\vis`) is not mounted;
  the 2.99 GB media archive is not accessible. A drive for video/originals is needed.
- Decide whether the Nexus's 230 events should be promoted to Atlas dossiers.
- Approve LAN exposure if other engines should connect over the network.
