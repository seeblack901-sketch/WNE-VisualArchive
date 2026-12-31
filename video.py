"""WNE Visual Archive — video probe, keyframes and scene detection (Phase 5).

Uses ffprobe/ffmpeg when they are installed. Source video files are read-only;
all outputs (keyframe JPEGs) go to the data volume under `video/<video_id>/`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
  id TEXT PRIMARY KEY,
  event_id TEXT,
  title TEXT NOT NULL DEFAULT '',
  source_path TEXT NOT NULL UNIQUE,
  source_sha256 TEXT NOT NULL DEFAULT '',
  bytes INTEGER,
  duration_s REAL,
  width INTEGER,
  height INTEGER,
  fps REAL,
  video_codec TEXT,
  audio_codec TEXT,
  probe_json TEXT NOT NULL DEFAULT '{}',
  rights TEXT NOT NULL DEFAULT 'unknown',
  authenticity_lane TEXT NOT NULL DEFAULT 'unverified',
  status TEXT NOT NULL DEFAULT 'probed',
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS video_keyframes (
  id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL,
  timestamp_s REAL NOT NULL,
  kind TEXT NOT NULL DEFAULT 'interval',
  path TEXT NOT NULL,
  width INTEGER,
  height INTEGER,
  sha256 TEXT NOT NULL DEFAULT '',
  scene_score REAL DEFAULT 0,
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_vk_video ON video_keyframes(video_id, timestamp_s);
CREATE TABLE IF NOT EXISTS video_transcripts (
  id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL,
  start_s REAL NOT NULL,
  end_s REAL,
  text TEXT NOT NULL,
  speaker TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'import',
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_vt_video ON video_transcripts(video_id, start_s);
CREATE VIRTUAL TABLE IF NOT EXISTS video_transcripts_fts USING fts5(text, speaker);
"""

VIDEO_EXT = ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v', '.mpg', '.mpeg')


def now():
    return datetime.now(timezone.utc).isoformat()


def ensure_schema(db):
    import sqlite3
    con = sqlite3.connect(str(db), timeout=30)
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def source_roots(root, data):
    """Directories the video pipeline is allowed to read.

    * /sources           — read-only bind mount in Docker (compose maps ./samples/videos)
    * WNE_VIDEO_ROOTS    — optional os.pathsep separated extra roots
    * <data>/videos      — uploaded videos
    * <app>/samples/videos — native dev fallback
    """
    roots = []
    env = os.environ.get('WNE_VIDEO_ROOTS') or ''
    for part in env.split(os.pathsep):
        if part.strip():
            roots.append(Path(part.strip()))
    roots.append(Path('/sources'))
    roots.append(Path(data) / 'videos')
    roots.append(Path(root) / 'samples' / 'videos')
    out, seen = [], set()
    for r in roots:
        try:
            key = str(r.resolve())
        except OSError:
            key = str(r)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def resolve_video_path(path, roots):
    """Resolve a caller-supplied path and confirm it is under an allowed root."""
    if not path:
        raise ValueError('path required')
    p = Path(path)
    candidates = []
    if p.is_absolute():
        candidates.append(p)
    else:
        for r in roots:
            candidates.append(Path(r) / p)
    for c in candidates:
        try:
            rp = c.resolve()
        except OSError:
            continue
        if not rp.is_file():
            continue
        if rp.suffix.lower() not in VIDEO_EXT:
            continue
        for r in roots:
            try:
                rr = Path(r).resolve()
            except OSError:
                continue
            try:
                rp.relative_to(rr)
                return rp
            except ValueError:
                continue
    raise FileNotFoundError('video not found under an allowed source root: %s' % path)


def ffmpeg_available():
    return bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def _run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout or b'').decode('utf-8', 'replace'), (r.stderr or b'').decode('utf-8', 'replace')


def _frac(s):
    try:
        if not s or s in ('0/0', 'N/A'):
            return None
        if '/' in str(s):
            a, b = str(s).split('/', 1)
            b = float(b)
            return round(float(a) / b, 3) if b else None
        return round(float(s), 3)
    except (TypeError, ValueError):
        return None


def probe_video(path, timeout=120):
    """Run ffprobe and return (ok, raw_dict, error)."""
    exe = shutil.which('ffprobe')
    if not exe:
        return False, {}, 'ffprobe is not installed in this runtime'
    try:
        code, out, err = _run([exe, '-v', 'error', '-print_format', 'json',
                               '-show_format', '-show_streams', str(path)], timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, {}, 'ffprobe timed out'
    if code != 0:
        return False, {}, (err or 'ffprobe failed')[:400]
    try:
        data = json.loads(out or '{}')
    except ValueError:
        return False, {}, 'ffprobe returned invalid JSON'
    return True, data, ''


def summarize_probe(data):
    fmt = data.get('format') or {}
    streams = data.get('streams') or []
    v = next((s for s in streams if s.get('codec_type') == 'video'), {})
    a = next((s for s in streams if s.get('codec_type') == 'audio'), {})
    duration = None
    try:
        duration = round(float(fmt.get('duration')), 3)
    except (TypeError, ValueError):
        pass
    return {
        'duration_s': duration,
        'width': v.get('width'), 'height': v.get('height'),
        'fps': _frac(v.get('avg_frame_rate')) or _frac(v.get('r_frame_rate')),
        'video_codec': v.get('codec_name') or '',
        'audio_codec': a.get('codec_name') or '',
        'bytes': int(fmt.get('size') or 0) or None,
        'bit_rate': fmt.get('bit_rate'),
        'format_name': fmt.get('format_name') or '',
        'has_audio': bool(a),
    }


def extract_keyframes(path, out_dir, interval=10.0, scene_threshold=0.30,
                      width=640, max_interval=80, max_scene=60, timeout=1200):
    """Extract interval keyframes and scene-change frames as JPEGs.

    Returns {'ok': bool, 'keyframes': [{timestamp_s, kind, file, scene_score}], 'error': str}
    """
    exe = shutil.which('ffmpeg')
    if not exe:
        return {'ok': False, 'keyframes': [], 'error': 'ffmpeg is not installed in this runtime'}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob('*.jpg'):
        try:
            old.unlink()
        except OSError:
            pass
    frames = []
    errors = []

    # 1. Interval frames: one every `interval` seconds
    if interval and interval > 0:
        pattern = str(out_dir / 'interval_%05d.jpg')
        cmd = [exe, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(path),
               '-vf', 'fps=1/%s,scale=%d:-2' % (interval, width),
               '-q:v', '4', pattern]
        try:
            code, out, err = _run(cmd, timeout=timeout)
            if code != 0:
                errors.append('interval: ' + (err or 'ffmpeg failed')[:300])
        except subprocess.TimeoutExpired:
            errors.append('interval: timeout')
        for i, f in enumerate(sorted(out_dir.glob('interval_*.jpg'))[:max_interval]):
            frames.append({'timestamp_s': round(i * interval, 3), 'kind': 'interval',
                           'file': f, 'scene_score': 0.0})
        for f in sorted(out_dir.glob('interval_*.jpg'))[max_interval:]:
            try:
                f.unlink()
            except OSError:
                pass

    # 2. Scene-change frames
    if scene_threshold and scene_threshold > 0:
        pattern = str(out_dir / 'scene_%05d.jpg')
        cmd = [exe, '-hide_banner', '-y', '-i', str(path),
               '-vf', "select='gt(scene,%s)',scale=%d:-2,showinfo" % (scene_threshold, width),
               '-fps_mode', 'vfr', '-q:v', '4', pattern]
        try:
            code, out, err = _run(cmd, timeout=timeout)
            if code != 0:
                errors.append('scene: ' + (err or 'ffmpeg failed')[-300:])
            times = [float(m) for m in re.findall(r'pts_time:([0-9.]+)', err or '')]
        except subprocess.TimeoutExpired:
            times = []
            errors.append('scene: timeout')
        scene_files = sorted(out_dir.glob('scene_*.jpg'))[:max_scene]
        for i, f in enumerate(scene_files):
            ts = times[i] if i < len(times) else None
            if ts is None:
                # fall back to position in the file list as an approximate time
                ts = 0.0
            frames.append({'timestamp_s': round(float(ts), 3), 'kind': 'scene',
                           'file': f, 'scene_score': scene_threshold})
        for f in sorted(out_dir.glob('scene_*.jpg'))[max_scene:]:
            try:
                f.unlink()
            except OSError:
                pass

    frames.sort(key=lambda x: (x['timestamp_s'], x['kind']))
    ok = bool(frames) and not (errors and len(errors) == 2)
    return {'ok': ok, 'keyframes': frames, 'error': '; '.join(errors)[:600]}


def new_id():
    return uuid.uuid4().hex[:24]
