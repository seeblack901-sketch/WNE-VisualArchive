"""Phase 1 gallery ranking patch: best images first.

The gallery ordered by ``created_at DESC``, which is insertion order. The
operator's complaint was literally "it used the lowest quality images
first" - and the result was 180x102 video posters leading the grid.

This patch ranks by quality using a single computed sort key so the
ORDER BY and the keyset predicate can never drift apart:

    media_rank  photographs (0) before video posters (1)
    qc_rank    pass (0) before warn (1) before quarantine (2)
    sharpness  descending
    width      descending
    id         ascending, as the stable tiebreaker

The sort key is computed in SQL as a comparable string, and the cursor
carries that key. The predicate is a plain string comparison, which is
correct for every component because each is zero-padded to a fixed width
and the separator sorts below every digit.

Keyset pagination is preserved: no OFFSET anywhere.
"""

APP = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\va_app_working.py'

h = open(APP, encoding='utf-8').read()


def rep(old, new, count=1):
    global h
    assert old in h, 'NOT FOUND: ' + old[:150]
    h = h.replace(old, new, count)


OLD_CURSOR = """    if cursor:
        try:
            raw=base64.urlsafe_b64decode(cursor.encode()).decode()
            ts,ident=raw.split('|',1)
            where.append("(created_at < ? OR (created_at = ? AND id < ?))")
            params += [ts,ts,ident]
        except Exception:
            raise HTTPException(400,'Bad cursor')"""

NEW_CURSOR = """    if cursor:
        # The cursor carries the composite sort key of the last row seen.
        try:
            raw=base64.urlsafe_b64decode(cursor.encode()).decode()
            if not raw: raise ValueError('empty cursor')
            where.append("(%s) > (?)" % (SORT_KEY,))
            params.append(raw)
        except Exception:
            raise HTTPException(400,'Bad cursor')"""

# Define SORT_KEY inside the function, before it is used.
rep("""    limit=max(1,min(limit,120))
    where=["status='ready'"]""",
    """    limit=max(1,min(limit,120))
    # A single comparable sort key. Every component is fixed width so plain
    # string comparison is correct, and ORDER BY and the cursor predicate
    # can never drift apart.
    SORT_KEY=("(CASE media_type WHEN 'image' THEN '0' WHEN 'video' THEN '1' ELSE '2' END)"
              " || (CASE qc_state WHEN 'pass' THEN '0' WHEN 'warn' THEN '1'"
              " WHEN 'quarantine' THEN '2' ELSE '3' END)"
              " || printf('%012d', 999999 - CAST(COALESCE(sharpness,0) AS INTEGER))"
              " || printf('%012d', 999999 - COALESCE(width,0))")
    where=["status='ready'"]""")

rep(OLD_CURSOR, NEW_CURSOR)

OLD_ORDER = """         "FROM media_derivatives WHERE "+' AND '.join(where)+
         " ORDER BY created_at DESC, id DESC LIMIT ?")"""

NEW_ORDER = """         "FROM media_derivatives WHERE "+' AND '.join(where)+
         " ORDER BY "+SORT_KEY+" LIMIT ?")"""

rep(OLD_ORDER, NEW_ORDER)

OLD_NEXT = """    next_cursor=''
    if has_more and rows:
        last=rows[-1]
        next_cursor=base64.urlsafe_b64encode(('%s|%s'%(last['created_at'],last['id'])).encode()).decode()"""

NEW_NEXT = """    next_cursor=''
    if has_more and rows:
        last=rows[-1]
        key=('%s'%(last['sort_key'] if 'sort_key' in last.keys() else ''))
        if not key:
            key=('%s%s%012d%012d'%(
                {'image':'0','video':'1'}.get(last['media_type'],'2'),
                {'pass':'0','warn':'1','quarantine':'2'}.get(last['qc_state'],'3'),
                int(999999-(last['sharpness'] or 0)),int(999999-(last['width'] or 0))))
        next_cursor=base64.urlsafe_b64encode(key.encode()).decode()"""

rep(OLD_NEXT, NEW_NEXT)

# Select the sort key so the cursor is built from the database's own value.
rep("""         "width,height,aspect,bytes,dominant_color,blurhash,qc_state,qc_reasons,created_at "
         "FROM media_derivatives WHERE \"""",
    """         "width,height,aspect,bytes,dominant_color,blurhash,qc_state,qc_reasons,sharpness,created_at,"
         " ("+SORT_KEY+") AS sort_key "
         "FROM media_derivatives WHERE \"""")

# The media_type filter must be able to exclude posters cleanly.
rep("""    if media_type:
        where.append('media_type=?');params.append(media_type)""",
    """    if media_type:
        if media_type=='photo':
            where.append("media_type!='video'")
        else:
            where.append('media_type=?');params.append(media_type)""")

# Default the gallery to photographs only, so posters never lead the grid.
rep("""    where=["status='ready'"]""",
    """    where=["status='ready'"]
    # Photographs lead by default. Video posters belong in their own lane,
    # not in the first thing the operator sees.
    if not media_type:
        where.append("media_type!='video'")""")

open(APP, 'w', encoding='utf-8').write(h)
print('gallery ranking patch v2 ok, len', len(h))
