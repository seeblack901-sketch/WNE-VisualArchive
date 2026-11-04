# WNE Visual Archive v2.9.0 — Foundation and specialist routing

## What changed and why

This release repairs the reliability and structure problems found in a live audit of v2.8, which measured
every endpoint, checked all 147 archive URLs against the network, and probed full-text APIs.

### Dead links replaced
Four URLs were confirmed gone and are no longer shipped as usable targets:

| Retired | Status | Replacement |
|---|---|---|
| `jfk.org/collection-landing` | 410 Gone | Sixth Floor Museum site search |
| `clevelandart.org/art/collection` | 404 | Cleveland Museum of Art root + working open-access API |
| `tnris.org` | host no longer resolves | Texas State Library and Archives Commission |
| `dallascityhall.com/.../archives` | 404 | Dallas City Hall root |

`GET /api/link-registry` now lists every archive URL with a health class:
`live`, `bot_blocked` (refuses scripted agents but works in a browser — not a dead link), or `unknown`.
Retired links stay documented with a reason and a Wayback-availability flag so original citations stay reachable.

### Provider resilience
Live discovery was silently returning results from only 3 of 5 catalogs. The cause was **not** dead URLs:
this machine runs antivirus TLS inspection ("AVG Web/Mail Shield"), which intermittently presents a
certificate chain containing an expired intermediate. Windows and Chrome accept it; Python's OpenSSL does not.

- Per-host circuit breaker, exponential backoff with jitter, and 3 attempts per request.
- Timeout raised from 7s to 20s; attempts were previously 1.
- Failure classification is explicit (`tls_verify`, `rate_limited`, `timeout`, `blocked`, `not_found`).
- **TLS verification is never disabled.** Operators behind an intercepting proxy may pin a CA bundle with `WNE_CA_BUNDLE`.
- `GET /api/providers/health` reports per-host success, latency, last error, and circuit state.
- `GET /api/discover` now returns `provider_status`, `catalogs_ok`, and `partial`, and says plainly:
  *"Results are partial: Wikimedia Commons (tls_verify). Other catalogs answered normally."*

### Per-event specialist routing
Previously every non-JFK event fell back to a generic six-item list, so `/api/events/mlk/research-plan`
returned "Sixth Floor Museum — JFK eyewitness films" for Martin Luther King Jr.

- `event_sources.json` gives all 67 events their own specialist source routing.
- `GET /api/events/{event_id}/sources` exposes it with health and search templates.
- JFK keeps its collection-specific specialist mapping.

### API surface consolidation
`/api/featured` and `/api/synthesis/*` are now derived from the Atlas so they cannot drift.
Featured boards are distinct: no two share a cover image (four previously reused one file).

## Verification
- Full suite: **52 passed** (10 new tests in `tests/test_foundation.py`).
- Live `/api/discover?provider=all` returns **24 results across all 5 catalogs** with zero errors.
- MLK research plan returns King Center, King Institute, Schomburg, FBI Vault — no JFK sources.
- Registry: 66 sources, 4 retirements, 67 of 67 events routed.

## Not changed
- No database migration. Originals, existing records, and the data directory are untouched.
- Discovery remains metadata-only. No original media is downloaded without explicit approval.
- Rights, authenticity lanes, and claim status remain separate fields.
- Loopback-only binding on port 18904.

## Next
Release 3.0 adds the text layer: `articles`, `quotes` and `claims` tables with SQLite FTS5, article extraction,
multilingual records, and Wayback recovery for deleted reporting.
