"""WNE Visual Archive — pure processing helpers used by background jobs.

Nothing here touches the database; app.py wires these to the job queue.
  * build_contact_sheet  — Pillow contact sheet from gallery photographs
  * ocr_image            — Tesseract OCR on a local image (if installed)
  * parse_subtitles      — SRT / WebVTT cue parser for transcripts
"""
from __future__ import annotations

import re
import shutil
import subprocess
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


# ---------------------------------------------------------------------------
# Contact sheets
# ---------------------------------------------------------------------------

def _font(size, bold=False):
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


def _safe(text):
    """Pillow's default font has no typographic glyphs; normalise to ASCII."""
    text = str(text or '')
    for a, b in (('\u2014', '-'), ('\u2013', '-'), ('\u2019', "'"), ('\u2018', "'"),
                 ('\u201c', '"'), ('\u201d', '"'), ('\u2026', '...'), ('\u00b7', '-'), ('\u2022', '-')):
        text = text.replace(a, b)
    return text.encode('ascii', 'ignore').decode('ascii')


def _fit_text(draw, text, font, max_width):
    """Trim text to fit max_width, adding an ellipsis."""
    text = (text or '').strip().replace('\n', ' ')
    if not text:
        return ''
    if draw.textlength(text, font=font) <= max_width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if draw.textlength(text[:mid] + '…', font=font) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + '…'


def _wrap(draw, text, font, max_width, lines=2):
    """Wrap caption into at most `lines` lines that fit max_width."""
    words = _safe(text).split()
    out, cur = [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            if cur:
                out.append(cur)
            cur = w
            if len(out) == lines:
                break
    if cur and len(out) < lines:
        out.append(cur)
    if len(out) == lines and ' '.join(out) != ' '.join(words):
        last = out[-1]
        while draw.textlength(last + '…', font=font) > max_width and len(last) > 1:
            last = last[:-1]
        out[-1] = last.rstrip() + '…'
    return out


def build_contact_sheet(items, out_path, title='', subtitle='', footer='',
                        columns=4, cell=340, max_photos=24):
    """Render a contact sheet from `items`.

    items: list of dicts with 'file' (path to a readable image) and 'caption'.
    Returns dict(width, height, count, captions).
    """
    items = [it for it in (items or []) if it.get('file') and Path(it['file']).is_file()][:max_photos]
    if not items:
        raise ValueError('No readable images for the contact sheet')
    title, subtitle, footer = _safe(title), _safe(subtitle), _safe(footer)

    columns = max(1, min(int(columns or 4), len(items)))
    cell = max(160, int(cell or 340))
    margin = 30
    gap = 16
    header_h = 96 if title else 18
    img_h = int(cell * 0.70)
    cap_h = 44
    footer_h = 34
    rows = (len(items) + columns - 1) // columns
    width = margin * 2 + columns * cell + (columns - 1) * gap
    height = margin + header_h + rows * (img_h + cap_h) + (rows - 1) * gap + footer_h + margin

    bg = (16, 18, 22)
    card = (27, 30, 36)
    text_col = (236, 232, 222)
    muted = (150, 148, 140)
    accent = (201, 168, 96)
    sheet = Image.new('RGB', (width, height), bg)
    draw = ImageDraw.Draw(sheet)

    f_title = _font(30)
    f_sub = _font(15)
    f_cap = _font(13)
    f_foot = _font(12)

    if title:
        draw.text((margin, margin - 4), _fit_text(draw, title, f_title, width - 2 * margin), font=f_title, fill=text_col)
        draw.line((margin, margin + 38, margin + 64, margin + 38), fill=accent, width=3)
        if subtitle:
            draw.text((margin, margin + 50), _fit_text(draw, subtitle, f_sub, width - 2 * margin), font=f_sub, fill=muted)

    y0 = margin + header_h
    placed = 0
    for idx, it in enumerate(items):
        r, c = divmod(idx, columns)
        x = margin + c * (cell + gap)
        y = y0 + r * (img_h + cap_h + gap)
        draw.rounded_rectangle((x, y, x + cell, y + img_h + cap_h), radius=8, fill=card)
        try:
            with Image.open(it['file']) as im0:
                im = ImageOps.exif_transpose(im0).convert('RGB')
                im = ImageOps.contain(im, (cell - 12, img_h - 12), Image.LANCZOS)
            ox = x + (cell - im.width) // 2
            oy = y + (img_h - im.height) // 2
            sheet.paste(im, (ox, oy))
            placed += 1
        except Exception:
            draw.text((x + 12, y + 12), 'image unavailable', font=f_cap, fill=muted)
        cap = it.get('caption') or 'Untitled'
        lines = _wrap(draw, cap, f_cap, cell - 18, lines=2)
        for li, line in enumerate(lines):
            draw.text((x + 10, y + img_h + 6 + li * 16), line, font=f_cap, fill=text_col)

    foot = footer or ('WNE Visual Archive  ·  %d images  ·  %s' % (placed, datetime.now(timezone.utc).strftime('%Y-%m-%d')))
    draw.text((margin, height - margin - 14), _fit_text(draw, foot, f_foot, width - 2 * margin), font=f_foot, fill=muted)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, 'JPEG', quality=88, optimize=True)
    return {'width': width, 'height': height, 'count': placed,
            'captions': [(it.get('caption') or '')[:160] for it in items]}


# ---------------------------------------------------------------------------
# OCR (Tesseract)
# ---------------------------------------------------------------------------

def tesseract_available():
    return bool(shutil.which('tesseract'))


def ocr_image(path, lang='eng', timeout=180):
    """Run Tesseract on a local image. Returns {ok, text, chars, engine, error}."""
    exe = shutil.which('tesseract')
    if not exe:
        return {'ok': False, 'text': '', 'chars': 0, 'engine': 'tesseract',
                'error': 'tesseract is not installed in this runtime'}
    if not Path(path).is_file():
        return {'ok': False, 'text': '', 'chars': 0, 'engine': 'tesseract',
                'error': 'image not found'}
    try:
        r = subprocess.run([exe, str(path), 'stdout', '-l', lang, '--psm', '3'],
                           capture_output=True, timeout=timeout)
        text = (r.stdout or b'').decode('utf-8', 'replace')
        if r.returncode != 0 and not text.strip():
            err = (r.stderr or b'').decode('utf-8', 'replace')[:300]
            return {'ok': False, 'text': '', 'chars': 0, 'engine': 'tesseract', 'error': err or 'tesseract failed'}
        # collapse whitespace-only lines
        lines = [ln.rstrip() for ln in text.splitlines()]
        clean = '\n'.join(ln for ln in lines if ln.strip())
        return {'ok': True, 'text': clean.strip(), 'chars': len(clean.strip()),
                'engine': 'tesseract', 'error': ''}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'text': '', 'chars': 0, 'engine': 'tesseract', 'error': 'timeout'}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'text': '', 'chars': 0, 'engine': 'tesseract', 'error': str(exc)[:300]}


# ---------------------------------------------------------------------------
# Subtitles
# ---------------------------------------------------------------------------

_TS = re.compile(r'(\d{1,2}):(\d{2}):(\d{2})[.,](\d{1,3})')
_TS_SHORT = re.compile(r'^(\d{1,2}):(\d{2})[.,](\d{1,3})$')


def parse_timestamp(s):
    s = (s or '').strip()
    m = _TS.search(s)
    if m:
        h, mi, sec, ms = m.groups()
        return int(h) * 3600 + int(mi) * 60 + int(sec) + int(ms.ljust(3, '0')[:3]) / 1000.0
    m = _TS_SHORT.match(s)
    if m:
        mi, sec, ms = m.groups()
        return int(mi) * 60 + int(sec) + int(ms.ljust(3, '0')[:3]) / 1000.0
    return None


def fmt_timestamp(seconds):
    seconds = max(0.0, float(seconds or 0))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return ('%02d:%02d:%05.2f' % (h, m, s)) if h else ('%02d:%05.2f' % (m, s))


def parse_subtitles(text):
    """Parse SRT or WebVTT into [{start_s, end_s, text, speaker}].

    Works with both formats: cue timing lines contain '-->' in HH:MM:SS,mmm or
    HH:MM:SS.mmm form (or MM:SS.mmm). Speaker labels like 'NAME:' are kept as
    plain text in `text`; `speaker` is filled only for VTT '<v Name>' tags.
    """
    cues = []
    if not text:
        return cues
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()
        if '-->' in line:
            left, _, right = line.partition('-->')
            start = parse_timestamp(left)
            end = parse_timestamp(right.strip().split(' ')[0].split('\t')[0])
            i += 1
            body = []
            while i < n and lines[i].strip() and '-->' not in lines[i]:
                body.append(lines[i].strip())
                i += 1
            joined = ' '.join(body).strip()
            speaker = ''
            m = re.match(r'^<v\s+([^>]+)>(.*)$', joined)
            if m:
                speaker, joined = m.group(1).strip(), m.group(2).strip()
            joined = re.sub(r'</?v[^>]*>', '', joined)
            joined = re.sub(r'<[^>]+>', '', joined)
            joined = re.sub(r'\{\\[^}]*\}', '', joined)
            if joined and start is not None:
                cues.append({'start_s': float(start), 'end_s': float(end if end is not None else start),
                             'text': joined.strip(), 'speaker': speaker})
        else:
            i += 1
    return cues
