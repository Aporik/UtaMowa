"""Match YouTube cover video titles to song master entries in memory (no DB writes).

Covers have no ``song_id``; titles usually read "曲名 / 原曲アーティスト (Cover) ...". A title matches a
song when one of its separator-split segments equals the song title (normalized), or when the song
title appears inside the video title together with one of the song's original artist names.
Ambiguous titles (several songs tie) are left unmatched rather than guessed.
"""
from collections import defaultdict
import re
import unicodedata

SEPARATORS = re.compile(
    r'[/／|｜\-–—~〜～「」『』【】\[\]()（）<>＜＞《》♪✧★☆・,、#＃]'
    r'|covered\s*by|\bcover(?:ed)?\b|歌ってみた|弾き語り|feat\.?|ft\.', re.IGNORECASE)
MIN_TITLE = 2  # normalized characters; one-character titles (嘘, 雫) need an exact segment and the artist
MIN_LOOSE_TITLE = 4  # substring matches without an artist name need a title at least this long


def norm(value):
    return re.sub(r'[\s\W_]+', '', unicodedata.normalize('NFKC', value or '').casefold())


def build_title_index(songs):
    """``songs``: dicts with id, title_native, title_latin, artists (original artist names/aliases)."""
    by_title = defaultdict(list)
    for song in songs:
        for title in {song.get('title_native'), song.get('title_latin')}:
            key = norm(title)
            if key:
                by_title[key].append(song)
    return by_title


def match_title(title, by_title, exclude=()):
    """Return the matched song id or None.

    ``exclude``: names of the covering singers. They are removed from the title first, so a singer
    whose name contains a song title (セレナーデ・オックスブラッド vs セレナーデ) does not match it.
    """
    title = unicodedata.normalize('NFKC', title or '')
    for name in sorted((unicodedata.normalize('NFKC', n) for n in exclude if n), key=len, reverse=True):
        title = re.sub(re.escape(name), ' / ', title, flags=re.IGNORECASE)
    normalized = norm(title)
    segments = {norm(part) for part in SEPARATORS.split(unicodedata.normalize('NFKC', title or ''))}
    segments.discard('')

    def has_artist(song):
        return any(len(norm(name)) >= 2 and norm(name) in normalized for name in song['artists'])

    exact = [song for key in segments for song in by_title.get(key, ())
             if len(key) >= MIN_TITLE or has_artist(song)]
    if exact:
        with_artist = [song for song in exact if has_artist(song)]
        pool = {song['id'] for song in (with_artist or exact)}
        return pool.pop() if len(pool) == 1 else None
    loose = [(key, song) for key, songs in by_title.items()
             if len(key) >= MIN_TITLE and key in normalized for song in songs]
    pool = [(key, song) for key, song in loose if has_artist(song)] or \
        [(key, song) for key, song in loose if len(key) >= MIN_LOOSE_TITLE]
    if not pool:
        return None
    longest = max(len(key) for key, _ in pool)
    ids = {song['id'] for key, song in pool if len(key) == longest}
    # A loose hit must not sit inside a longer word of the title (ヴァンパイア in ヴァンパイアガール).
    if len(ids) != 1:
        return None
    key = next(key for key, _ in pool if len(key) == longest)
    if not any(key in segment and (segment == key or has_artist(next(s for k, s in pool if k == key)))
               for segment in segments):
        return None
    return ids.pop()
