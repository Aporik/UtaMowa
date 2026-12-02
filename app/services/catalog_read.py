"""Map the normalized catalog to frontend read contracts."""
from app.repositories.catalog_read import CatalogReadRepository
from app.services.avatar_assets import avatar_variants, public_base

class CatalogRead:
    def __init__(self, session):
        self.repository = CatalogReadRepository(session)
        self._artists = None
        self._artist_by_id = {}
    @property
    def query_ms(self): return self.repository.query_ms
    @property
    def query_count(self): return self.repository.query_count

    def artists(self):
        if self._artists is None:
            self._artists = self.repository.artists()
            image_base = public_base()
            for artist in self._artists:
                artist["avatar_variants"] = avatar_variants(artist.get("spotify_image_url"), image_base)
        return self._artists
    def artist(self, artist_id):
        if self._artists is not None:
            return next((a for a in self._artists if a["id"] == artist_id), None)
        if artist_id not in self._artist_by_id:
            rows = self.repository.artists(artist_id=artist_id)
            artist = rows[0] if rows else None
            if artist is not None:
                artist["avatar_variants"] = avatar_variants(artist.get("spotify_image_url"), public_base())
            self._artist_by_id[artist_id] = artist
        return self._artist_by_id[artist_id]
    def stream_groups(self):
        return self.repository.stream_groups()

    def live_streams(self, offset, limit, include_upcoming=False):
        result = self.repository.live_streams(offset, limit, include_upcoming)
        image_base = public_base()
        for row in result['items']:
            row['avatar_variants'] = avatar_variants(row.get('avatar_url'), image_base)
        return result

    def lives(self, artist_id, offset, limit):
        result = self.repository.lives(artist_id,offset,limit)
        for row in result["items"]:
            row["artist_id"] = artist_id
        return result
    def covers(self, artist_id, offset, limit, order='latest'):
        return self.repository.covers(artist_id, offset, limit, order)
    def live(self, key): return self.repository.live(key)
    def explore_songs(self, **kwargs):
        from app.repositories.song_explore import explore
        if kwargs.get('kind') == 'original':
            from app.services.music_tags import MusicTagCatalogUnavailable, tag_rows
            try:
                kwargs['music_tags'] = tag_rows()
            except MusicTagCatalogUnavailable:
                if kwargs.get('genres') or kwargs.get('moods'):
                    raise
                kwargs['music_tags'] = []
            page = with_title_answers(explore(self.repository.session, repository=self.repository, **kwargs))
            return with_korean_names(self.repository.session, page, 'original')
        page = explore(self.repository.session, repository=self.repository, **kwargs)
        return with_korean_names(self.repository.session, page, kwargs.get('kind'))
    def song_performers(self, song_key, agency):
        from app.repositories.song_explore import performers
        return performers(self.repository, song_key, agency)
    def search_performers(self, q, agency='all', artist_id=None):
        return self.repository.search_performers(q,agency,artist_id)
    def search(self, q, offset, limit, artist_id=None, song_key=None, agency=None, artist_ids=None, start=None, end=None):
        return self.repository.search(q,offset,limit,artist_id,song_key,agency,artist_ids,start,end)
    def concerts(self, offset, limit, artist_id=None, start=None, end=None):
        return self._concert_dates(self.repository.concerts(offset,limit,artist_id,start,end))
    def concert(self, key):
        rows = self._concert_dates(self.repository.concerts(0,1,key=key))["items"]
        return rows[0] if rows else None
    @staticmethod
    def _concert_dates(page):
        for row in page["items"]:
            value = row["starts_at"] or row.pop("event_date", None)
            row["starts_at"] = value.isoformat() if value else ""
        return page
    def albums(self, artist_id): return self.repository.albums(artist_id=artist_id)
    def album(self, key):
        rows = self.repository.albums(key=key)
        if not rows: return None
        rows[0]["tracks"] = self.repository.tracks(key)
        return rows[0]
    def lyrics(self, key): return self.repository.lyrics(key)

    def statistics(self, artist_id):
        rows, months = self.repository.statistic_rows(artist_id)
        songs, originals = [], {}
        rank, previous = 0, None
        for index,row in enumerate(rows):
            if previous != row["count"]: rank = index+1
            previous = row["count"]
            songs.append({"key":row["song_key"],"title":row["title"],"titleKo":row["title_ko"],
                          "artist":row["artist"],"artistKo":row["artist_ko"],
                          "searchText":row["search"],"count":row["count"],"rank":rank,"lastPerformedAt":row["last_date"]})
            for artist in row["originals"]:
                entry = originals.setdefault(artist["key"],{**artist,"count":0})
                entry["nameKo"] = entry.get("nameKo") or artist.get("nameKo")
                entry["count"] += row["count"]
        total = sum(s["count"] for s in songs)
        ranked = sorted(originals.values(),key=lambda a:(-a["count"],a["key"]))
        for artist in ranked: artist["percentage"] = artist["count"]/total*100 if total else 0
        return {"archives":sum(m["total"] for m in months),"archivesWithSetlist":sum(m["with_setlist"] for m in months),
                "performances":total,"uniqueSongs":len(songs),"uniqueArtists":len(ranked),"songs":songs,"artists":ranked,
                "activity":[{"month":m["month_key"],"count":m["activity_count"]} for m in months if m["month_key"] and m["activity_count"]]}


def with_title_answers(page):
    """Add the title quiz translation and reading (file answers plus hand edits) to original items."""
    from app.services.quiz_room_pool import title_answers
    answers = title_answers()
    for item in page['items']:
        found = answers.get(item.get('recording_id')) or answers.get(item.get('lyrics_recording_id')) or {}
        item['title_translation_ko'] = found.get('ko_translation')
        item['title_reading_ko'] = found.get('ko_reading')
    return page


_title_index: tuple[float, dict] | None = None


def _cover_title_index(session):
    """Song titles for matching cover video titles (same matcher as recommendations), cached 10 min."""
    global _title_index
    import time
    from app.repositories.utawaku_recommend import song_names
    from app.services.cover_song_match import build_title_index
    if _title_index is None or time.monotonic() - _title_index[0] > 600:
        _title_index = (time.monotonic(), build_title_index(song_names(session)))
    return _title_index[1]


def with_korean_names(session, page, kind):
    """Add `artist_name_ko` (singers' Korean names) and, for covers, `song_title_ko` (Korean title of the
    song matched from the video title). Display only; nothing is stored."""
    from sqlalchemy import text
    items = page['items']
    if kind not in ('cover', 'original') or not items or session is None:
        return page
    split = lambda value: [part for part in (value or '').split(' · ') if part]
    names = {name for item in items for name in split(item.get('artist_name'))}
    korean = dict(session.execute(text("""SELECT DISTINCT ON (name_native) name_native,name_ko FROM artists
        WHERE name_native=ANY(:names) AND archived_at IS NULL AND name_ko IS NOT NULL
        ORDER BY name_native,show_in_catalog DESC,id"""), {'names': list(names)}).all()) if names else {}
    for item in items:
        parts = split(item.get('artist_name'))
        item['artist_name_ko'] = (' · '.join(korean.get(p, p) for p in parts)
                                  if any(p in korean for p in parts) else None)
    if kind == 'cover':
        from app.services.cover_song_match import match_title
        index = _cover_title_index(session)
        matched = {item['key']: match_title(item['title'], index, exclude=split(item.get('artist_name')))
                   for item in items}
        ids = [sid for sid in matched.values() if sid]
        titles = dict(session.execute(text("""SELECT id,title_ko FROM songs WHERE id=ANY(:ids)
            AND title_ko IS NOT NULL"""), {'ids': ids}).all()) if ids else {}
        for item in items:
            item['song_title_ko'] = titles.get(matched[item['key']])
    return page
