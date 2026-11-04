# WNE Visual Archive v2.7 — performance and visual presentation

- Improved gallery card size, source image containment, dark editorial design, accessible focus states, and wider evidence inspector.
- Discovery now waits for explicit FIND EVIDENCE instead of blocking initial view with multiple live archive requests.
- Manual **Load more** replaces automatically firing additional slow network searches during scrolling.
- Discovery requests 12 results per provider/page rather than 30; this can reduce response payloads but does not guarantee lower provider latency.
- Browser previews remain remote links and may be low resolution or unavailable; no unauthorized bulk image download.
- No database migrations. Original assets and local records are not modified.
- v2.7 is not a complete high-resolution album ingestion engine. Next: rights-aware local thumbnail/full-image cache and source-specific resolution metadata.
