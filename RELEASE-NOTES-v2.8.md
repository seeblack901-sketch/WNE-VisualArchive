# WNE Visual Archive v2.8.0 — Investigation Atlas

## Built
- Added a searchable hierarchical Investigation Atlas backed by `investigation_atlas.json`.
- Atlas entries report actual local asset/candidate counts and are labeled `catalog_scaffold` or `research_lead`; research claims default to `unassessed`.
- Added an image-led Atlas launch page with feature lanes, dossier navigation, and clear labels that generated cover art is illustrative—not archival evidence.
- Fixed featured dossiers with missing event IDs and stopped assigning Tier 0 to every unranked event. Editorial priority and claim status are now distinct.
- Expanded the live roadmap through approved acquisition, video evidence, claim-source graph, geography, and WNE integrations.
- Added `ROADMAP.md` with staged scope, acceptance gates, rights rules, and scale-up criteria.

## Safety and limits
- No external media was downloaded; existing originals and user records were not changed by Atlas reads.
- The new international-policy and legal topics are research leads, not findings. Their claims remain unassessed until source records are reviewed.
- The bundled featured images are generated concept art and are explicitly labeled as non-evidence.
- Existing API host and port remain `127.0.0.1:18904`; original media auto-download remains disabled.

## Next
Release 2.9 should add a real, rights-aware, resumable acquisition queue with explicit per-item approval, estimated size, pause/cancel, checksum validation, and no bypass of source controls.
