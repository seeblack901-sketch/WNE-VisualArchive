# Spatial Data

**Status: PARTIALLY IMPLEMENTED — scaffold from earlier versions; not extended in this cycle.**
0 spatial leads and 0 camera pairs are currently stored.

## Tables

`spatial_leads(id, event_id, title, location_name, latitude, longitude, altitude_m,
coordinate_reference DEFAULT 'EPSG:4326', coordinate_accuracy_m, capture_date, depicted_date,
asset_type, format, source_name, source_url, rights DEFAULT 'unknown', historical_accuracy
DEFAULT 'unassessed', verification DEFAULT 'unreviewed', notes, status DEFAULT 'discovered',
created_at)`.

`camera_pairs` (two-camera / viewpoint pairing records) exists with `GET/POST
/api/spatial/camera-pairs[/{event_id}]`.

## Routes (existing)

| Route | Purpose |
|---|---|
| `GET /api/spatial/providers` | supported spatial source registry |
| `GET /api/spatial/dossier/{event_id}` | event dossier spatial bundle |
| `POST /api/spatial/leads` | add a spatial lead (lat/lon, accuracy, rights, verification) |
| `GET /api/spatial/export/{event_id}` | export spatial records |
| `GET /api/spatial/map/{event_id}` | map payload |
| `GET /api/spatial/layers/{event_id}` | layer breakdown |
| `GET /api/spatial/camera-pairs/{event_id}` | camera pairs for an event |

UI: **Geography → Spatial / VR** (`renderSpatial`).

## Data discipline

- Every coordinate carries `coordinate_accuracy_m`, `historical_accuracy` (unassessed by default)
  and `verification` (unreviewed by default). A plotted point is not a verified location.
- Rights are recorded per record (`unknown` default).
- Uncertainty: the fields exist so a map can draw accuracy circles; the current map rendering
  has not been rebuilt this cycle to display them.

## Not built yet

- GIS source ingestion (OSM/NARA maps, georeferenced historical maps).
- Uncertainty-aware map rendering and time-slider.
- 3D / VR exports (e.g. glTF) and a spatial viewer.
- Any real spatial records for JFK / USS Liberty / other events.
