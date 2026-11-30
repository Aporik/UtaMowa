"""Read-only SQL for the quizzes. Only single-singer setlist rows of catalog artists are used."""
from sqlalchemy import text

# A performance credited to exactly one catalog artist, in a visible archive.
SINGLE_SINGER = """FROM performances p
 JOIN performance_artists pa ON pa.performance_id=p.id
 JOIN artists a ON a.id=pa.artist_id AND a.archived_at IS NULL AND a.show_in_catalog
 JOIN live_archives l ON l.id=p.archive_id AND l.archived_at IS NULL
 JOIN videos v ON v.id=l.video_id AND v.archived_at IS NULL
 WHERE p.archived_at IS NULL AND p.song_id IS NOT NULL
   AND NOT EXISTS(SELECT 1 FROM performance_artists other
                  WHERE other.performance_id=p.id AND other.artist_id<>pa.artist_id)"""
# Embeddable playback needs a public video; members-only archives are usually 'unknown'.
PLAYABLE = "v.availability='public'"
VISIBLE = "v.availability IN ('public','unlisted','unknown')"


def artist_song_counts(session, song_ids):
    """(artist_id, song_id, performances) for the given songs."""
    return session.execute(text(f"""SELECT pa.artist_id,p.song_id,count(*) n {SINGLE_SINGER}
      AND {VISIBLE} AND p.song_id=ANY(:songs) GROUP BY 1,2"""), {'songs': list(song_ids)}).all()


def artists(session, artist_ids):
    rows = session.execute(text("""SELECT a.id,a.name_native name,a.name_ko,a.avatar_url,g.name_native agency
      FROM artists a LEFT JOIN agencies g ON g.id=a.agency_id AND g.archived_at IS NULL
      WHERE a.id=ANY(:ids)"""), {'ids': list(artist_ids)}).mappings()
    return {row['id']: dict(row) for row in rows}


def songs(session, song_ids):
    rows = session.execute(text("""SELECT s.id,s.title_native title,s.title_ko,
      (SELECT string_agg(oa.name_native,' · ' ORDER BY sa.position,sa.id) FROM song_artists sa
       JOIN artists oa ON oa.id=sa.artist_id AND oa.archived_at IS NULL WHERE sa.song_id=s.id) original_artist
      FROM songs s WHERE s.id=ANY(:ids) AND s.archived_at IS NULL"""), {'ids': list(song_ids)}).mappings()
    return {row['id']: dict(row) for row in rows}


def latest_clips(session, pairs):
    """Most recent public performance for each (artist_id, song_id) pair."""
    if not pairs:
        return {}
    rows = session.execute(text(f"""SELECT DISTINCT ON (pa.artist_id,p.song_id)
      pa.artist_id,p.song_id,p.archive_id,v.platform_video_id video_id,p.start_seconds
      {SINGLE_SINGER} AND {PLAYABLE}
      AND (pa.artist_id,p.song_id) IN (SELECT * FROM unnest(CAST(:artists AS int[]),CAST(:songs AS int[])))
      ORDER BY pa.artist_id,p.song_id,l.broadcast_at DESC NULLS LAST,p.id DESC"""),
        {'artists': [a for a, _ in pairs], 'songs': [s for _, s in pairs]}).mappings()
    return {(row['artist_id'], row['song_id']): dict(row) for row in rows}


def latest_song_clips(session, song_ids):
    """Most recent public solo performance of each song by any catalog artist."""
    if not song_ids:
        return {}
    rows = session.execute(text(f"""SELECT DISTINCT ON (p.song_id)
      pa.artist_id,p.song_id,p.archive_id,v.platform_video_id video_id,p.start_seconds
      {SINGLE_SINGER} AND {PLAYABLE} AND p.song_id=ANY(:songs)
      ORDER BY p.song_id,l.broadcast_at DESC NULLS LAST,p.id DESC"""), {'songs': list(song_ids)}).mappings()
    return {row['song_id']: dict(row) for row in rows}


def singer_pool(session, min_performances):
    """Catalog artists with enough playable solo performances, with agency names."""
    return [dict(row) for row in session.execute(text(f"""SELECT pa.artist_id id,count(*) n
      {SINGLE_SINGER} AND {PLAYABLE} GROUP BY 1 HAVING count(*)>=:min"""),
        {'min': min_performances}).mappings()]


def random_performances(session, artist_ids):
    """One random playable solo performance for each artist."""
    rows = session.execute(text(f"""SELECT t.artist_id,x.* FROM unnest(CAST(:artists AS int[])) t(artist_id)
      CROSS JOIN LATERAL (SELECT p.id performance_id,p.archive_id,p.song_id,p.start_seconds,p.end_seconds,
        v.platform_video_id video_id,l.broadcast_at
        {SINGLE_SINGER} AND {PLAYABLE} AND pa.artist_id=t.artist_id
        ORDER BY random() LIMIT 1) x"""), {'artists': list(artist_ids)}).mappings()
    return [dict(row) for row in rows]


def song_singers(session, song_ids):
    """Artists with a visible solo performance of each song (for hard distractors)."""
    rows = session.execute(text(f"""SELECT p.song_id,array_agg(DISTINCT pa.artist_id) artists
      {SINGLE_SINGER} AND {VISIBLE} AND p.song_id=ANY(:songs) GROUP BY 1"""), {'songs': list(song_ids)}).all()
    return {song_id: set(artist_ids) for song_id, artist_ids in rows}
