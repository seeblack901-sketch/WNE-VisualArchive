# Video Pipeline

**Status: BUILT AND TESTED for probe → keyframes → transcript ingest → search** (2026-12-31)
**Tooling:** ffprobe/ffmpeg installed in the Docker image (`apt-get install ffmpeg`), Tesseract for OCR.
**Sources:** read-only files under `/sources` (bind mount `./samples/videos`) or `data/videos/`
(plus optional `WNE_VIDEO_ROOTS`). Originals are never written to.

## What exists

| Piece | Class | Evidence |
|---|---|---|
| Probe + register (`video_probe` job) | BUILT AND TESTED | 4 real JFK-related clips registered: sha256, duration, W×H, fps, codecs, probe JSON |
| Interval keyframes (ffmpeg `fps=1/N`) | BUILT AND TESTED | 80 keyframes across 4 videos, JPEG 640 px wide |
| Scene-change keyframes (`select='gt(scene,TH)',showinfo`) | BUILT AND TESTED | scene timestamps parsed from `pts_time:` (e.g. 20.833 s on the Dealey Plaza clip) |
| Transcript ingest (SRT/VTT/segments/text) | BUILT AND TESTED | 10 timed segments for the Kiriakou clip, FTS5 indexed |
| Transcript search with timestamps | BUILT AND TESTED | `GET /api/video/search?q=Kennedy assassination` → hit at 00:29.99 |
| Transcription itself | HOST SCRIPT (not in container) | `build/transcribe_video.py` with faster-whisper `base` on the host |
| Video page in the UI | BUILT AND TESTED | Studio → Video & Film: keyframe strips, transcript, search box |
| Upload endpoint | NOT STARTED | add files to `samples/videos/` then ingest by path |
| Object/scene classification, face detection | NOT STARTED | — |

## API

```
GET  /api/video/catalog                     registered videos + keyframe/transcript counts
GET  /api/video/sources                     video files found under the source roots
POST /api/video/ingest                      {path, event_id, title, rights} → video_probe job
POST /api/video/{id}/keyframes?run_now=1    interval, scene_threshold, width → video_keyframes job
GET  /api/video/{id}                        probe, keyframes (URL + timestamp), transcript
POST /api/video/{id}/transcript             {segments:[{start_s,end_s,text,speaker}]} | {srt|vtt} | {text}
GET  /api/video/search?q=                   FTS5 phrase search, returns timestamps + video title
GET  /video/<video_id>/<file>.jpg           keyframe files
```

Both jobs can run in the background (default `run_now` omitted → queued for the worker) or inline
(`run_now=1` → synchronous, used in verification and tests).

## How it works

1. `POST /api/video/ingest` validates the path is under an allowed root and enqueues a
   `video_probe` job. The handler runs `ffprobe -print_format json -show_format -show_streams`,
   summarises duration/dimensions/fps/codecs/bitrate, computes SHA-256, and upserts a `videos` row
   by `source_path`.
2. `POST /api/video/{id}/keyframes` runs `ffmpeg`:

   - interval: `-vf fps=1/<interval>,scale=<width>:-2 -q:v 4 interval_%05d.jpg`
   - scene: `-vf select='gt(scene,<threshold>)',scale=<width>:-2,showinfo -fps_mode vfr -q:v 4 scene_%05d.jpg`
     with `pts_time:` values parsed from the showinfo stderr lines.

   Files are written to `/app/data/video/<video_id>/` and recorded in `video_keyframes`
   (timestamp, kind, dimensions, sha256). Interval cap 80 frames, scene cap 60 frames.
3. `POST /api/video/{id}/transcript` accepts timed segments, SRT or WebVTT text
   (`processing.parse_subtitles` handles `HH:MM:SS,mmm`, `HH:MM:SS.mmm`, `MM:SS.mmm` and
   `<v Name>` voice tags), or plain text (stored as one segment 0..duration). It replaces any
   previous transcript for that video in `video_transcripts` and `video_transcripts_fts`.
4. `GET /api/video/search` queries the FTS5 table with a phrase match (falls back to LIKE on an
   FTS error) and returns `{video_id, title, event_id, start_s, end_s, timestamp, text}`.

## Transcription on the host

`build/transcribe_video.py` (host only; needs `faster-whisper` + cached models + ffmpeg):

```cmd
python build\transcribe_video.py "samples\videos\CLIP.mp4" --model base --out clip.srt ^
  --api http://127.0.0.1:18904 --video-id <id>
```

It decodes audio with `ffmpeg -vn -ac 1 -ar 16000 -f f32le` and passes a numpy array to
`faster_whisper.WhisperModel.transcribe` — the installed faster-whisper/PyAV pair fails when
given a file path directly (`open() got an unexpected keyword argument 'metadata_errors'`).

Known limitation from real clips: two of the sample clips had non-English or music-bed audio and
produced no usable transcript; the Kiriakou interview clip transcribed cleanly (10 segments).
The Whisper model is not baked into the container image (its cache lives on the host).

## Real results (2026-12-31)

| Video | Duration | Keyframes | Transcript |
|---|---|---|---|
| `What REALLY Happened to JFK on 11-22-63 from the Dealey Plaza Window.mp4` | 24.1 s | 4 (3 interval + 1 scene at 20.8 s) | — |
| `Nixon and CIA Talk about Kennedy Assassination.mp4` | 172.6 s | 22 | — |
| `Mike Pompeo begged Trump not to release JFK files.mp4` | 119.3 s | 37 | — |
| `HatsOff - CIA whistleblower John Kiriakou says no JFK assassination files will ....mp4` | 69.2 s | 17 | 10 segments (faster-whisper base) |

Search check: `Kennedy assassination` → 1 hit at `00:29.99`; `documents` → 3 hits.

## Known issues

- On the 172 s AV1 clip the scene-detection pass printed a thread error
  (`Terminating thread with return code -22`); interval keyframes were still produced and the job
  completed. The error text is returned in the job result for honesty.
- `fps` came back as 38.68 on the Kiriakou clip — that is the source's reported average frame
  rate, not adjusted.
- Transcripts and keyframes are stored in the Docker volume; re-ingesting the same path updates
  the same `videos` row.
