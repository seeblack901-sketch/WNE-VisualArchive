FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WNE_ARCHIVE_DATA=/app/data

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ffmpeg tesseract-ocr \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py event_collections.json event_sources.json investigation_atlas.json \
     link_registry.json schema_text_layer.sql lan_config.json nexus_seed.json peers.json commons_categories.json ./
COPY static ./static
COPY app-manifests ./app-manifests
COPY qc_agent.py provenance_audit.py media_pipeline.py desk.py jobs.py processing.py video.py connectors.py cite.py ./
COPY build ./build
COPY data/archive_map.json ./archive_map.json

RUN useradd --create-home --uid 10001 wne \
 && mkdir -p /app/data /app/data/originals /app/data/thumbs /app/data/display_variants \
 && chown -R wne:wne /app

USER wne

EXPOSE 18904

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -fsS http://127.0.0.1:18904/health || exit 1

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "18904", "--workers", "1"]
