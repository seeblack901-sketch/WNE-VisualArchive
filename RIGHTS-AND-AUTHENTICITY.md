# Rights and authenticity

These are separate fields and must never be merged.

## Rights vocabulary

`unknown` · `public-domain` · `cc-by` · `cc-by-sa` · `permission` · `restricted`

Rules in force:
- Unknown rights are never treated as public domain. Default is `unknown`.
- Discovery records the rights as supplied by the source; it never upgrades them.
- A source with `restricted` rights may not be reproduced or published.
- A derivative inherits the rights of its source. The Image Desk records `rights` as passed in
  (from the source record) and marks `authenticity_lane = recreation`.
- Public-domain determination is never inferred from age or public visibility; it must come
  from the source record (e.g. Project Gutenberg "Public domain in the USA", an official US
  Government work, `public-domain` in a catalogue record).

## Authenticity lanes

`unverified` · `archive` · `recreation` (with `recreation_kind`: reenactment, ai_generated, cgi,
composite, illustration, simulation, other).
- A treatment of an image is always a `recreation` derivative, never the original.
- The Image Desk copies are never promoted to gallery evidence.
- An `archive` lane item needs a documented basis (record URL, photographer, negative id, etc.).
- A reconstruction is never presented as a historical photograph.

## What we hold today

- Curated photographs: local picks with captions and `rights: unknown` unless the source was
  documented; the original scan dimensions are recorded.
- Crawled images: sourced from Wikimedia Commons / Library of Congress / Internet Archive via the
  discovery API; licence strings recorded when the catalogue supplied them. `rights` defaults to
  `unknown` unless a license is known — seen as `unknown` in the gallery filter.
- Text corpus: 14 Warren Commission hearing volumes from Project Gutenberg (public domain, US
  Government work) marked `rights_status=public-domain`, `authenticity_lane=archive`.
