#!/usr/bin/env python3
"""Transcribe a video/audio file with local faster-whisper and write SRT.

Runs on the host (faster-whisper + cached CTranslate2 models). Optionally
POSTs the timed segments to the running Visual Archive so the transcript is
searchable:

    python transcribe_video.py clip.mp4 --model base --out clip.srt \
        --api http://127.0.0.1:18904 --video-id <id>

No audio leaves the machine; the model runs locally.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path


def fmt_ts(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def write_srt(segments, out_path: Path):
    lines = []
    for i, seg in enumerate(segments, 1):
        lines.append(str(i))
        lines.append("%s --> %s" % (fmt_ts(seg["start_s"]), fmt_ts(seg["end_s"])))
        lines.append(seg["text"].strip())
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--model", default="base")
    ap.add_argument("--language", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--api", default="")
    ap.add_argument("--video-id", default="")
    ap.add_argument("--beam-size", type=int, default=5)
    args = ap.parse_args()

    src = Path(args.source)
    if not src.is_file():
        print("missing source:", src, file=sys.stderr)
        return 2
    try:
        from faster_whisper import WhisperModel
        import numpy as np
    except ImportError:
        print("faster-whisper is not installed", file=sys.stderr)
        return 2

    # Decode audio to 16 kHz mono float32 with ffmpeg (avoids the PyAV decoder).
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"],
                         capture_output=True)
    if dec.returncode != 0 or not dec.stdout:
        print("ffmpeg audio decode failed:", dec.stderr.decode("utf-8", "replace")[-300:], file=sys.stderr)
        return 2
    audio = np.frombuffer(dec.stdout, dtype=np.float32)

    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    kw = {"beam_size": args.beam_size, "vad_filter": True}
    if args.language:
        kw["language"] = args.language
    segments, info = model.transcribe(audio, **kw)
    out = []
    for s in segments:
        out.append({"start_s": round(float(s.start), 3), "end_s": round(float(s.end), 3),
                    "text": (s.text or "").strip(), "speaker": ""})
    print("language:", getattr(info, "language", "?"), "duration_s:", round(float(info.duration), 1),
          "segments:", len(out))
    srt_path = Path(args.out) if args.out else src.with_suffix(".srt")
    write_srt(out, srt_path)
    print("wrote", srt_path)
    for s in out[:6]:
        print("  [%7.2f] %s" % (s["start_s"], s["text"][:110]))

    if args.api and args.video_id:
        body = json.dumps({"segments": out, "source": "faster-whisper:" + args.model}).encode("utf-8")
        req = urllib.request.Request(args.api.rstrip("/") + "/api/video/%s/transcript" % args.video_id,
                                     data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as r:
            print("posted transcript:", r.status, r.read().decode("utf-8", "replace")[:200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
