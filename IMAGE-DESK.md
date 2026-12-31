# Image Desk

**Status: BUILT AND TESTED** (backend + Studio UI in the container)

Purpose: take an authentic source image and produce documented, reproducible, labelled
derivatives for presentations, evidence boards, documents — without touching the original.

## Guarantees

1. **The source is never modified.** Every derive hashes the source before and after; if the
   hashes differ the request fails with 500. Output goes to `data/display_variants/<id>.jpg`.
2. **Every output is a labelled derivative.** Default label is
   `"<treatment> - Modern derivative treatment - not the original archival image"`.
   `authenticity_lane` is `recreation`; `rights` is inherited from the source (default `unknown`).
3. **Recipes are stored.** `image_desk.recipe` is the JSON recipe, `source_sha256`, `output_sha256`,
   `category`, label, validity and `created_at` are recorded. Re-running the recipe reproduces the output.
4. **No path escape.** Only images under `static/gallery/` or `data/derivatives/` can be used as sources.

## Operations (Pillow only; no AI needed)

| Group | Op | Range |
|---|---|---|
| geometry | rotate, resize (width), crop (fractional), flip (h/v) | rotate −180..180°, resize 0..4000 px |
| adjust | brightness, contrast, exposure, saturation, temperature | −100..100 (saturation 0..200 %) |
| detail | sharpness, noise reduction, blur | 0..200, 0..100, 0..60 px |
| photo | vignette, grain, fade, sepia, grayscale | 0..100, 0..100, 0..100, 0..100, 0..1 |

## Presets

`clean`, `documentary-neutral`, `archival-grayscale`, `high-contrast-evidence`,
`film-still`, `vintage-photograph`, `historical-print`, `newspaper-archive` — each a named recipe
in `desk.py` (`PRESETS`).

## API

```
GET    /api/desk/catalog              ops, presets, categories, treatment notice
GET    /api/desk/sources?q=&event=    source images (curated picks + QC-passed crawled)
POST   /api/desk/derive               {source, recipe, label, category, treatment, rights}
GET    /api/desk/derivatives?source=  saved derivatives (url = /desk/<file>)
GET    /api/desk/derivative/{id}
DELETE /api/desk/derivative/{id}      removes only the derivative
GET    /desk/<file>                   static derivative files
```

## UI

Studio → **Image Desk**: source grid (120 images), large preview, preset buttons, 15 sliders,
label field, category selector, status line ("Saved as derivative <id>. Original untouched.").
Derived image is written after a 350 ms debounce and the previous preview derivative is removed
so the desk does not accumulate slider caches.

## Not in this version

- Layers, compositing, masks, feathering, background removal, text overlays, contact sheets.
- Face detection / subject segmentation (SAM, MediaPipe, OpenCV) — needs a local model; not installed.
- Export to PNG with alpha.
