"""Original-song MVs for the multiplayer "title quiz" rooms (beta, 2026-12-01).

Candidates are the original songs with an official-channel MV, the same list as the world cup's
"MV만" scope (`explore_songs(kind='original', published_only=True, mv_only=True)`), limited to public
videos with a known length. Nothing is written; the list is cached in process memory for 10 minutes.
"""
from __future__ import annotations

from dataclasses import dataclass
import random
import re
import time
from threading import Lock

from sqlalchemy import text

from app.repositories import quiz as quiz_repository
from app.services.catalog_read import CatalogRead

TTL_SECONDS = 600
# Agencies that can be picked on their own, like "누가 불렀게?"; everyone else is under "all".
SELECTABLE_AGENCIES = ('KAMITSUBAKI', 'RK Music', 'RIOT MUSIC', 'Re:AcT')
MIN_SONGS = 4
INTRO_SECONDS = 15
OUTRO_SECONDS = 10


@dataclass(frozen=True)
class Song:
    video_id: str
    recording_id: int | None
    title: str
    title_ko: str | None
    artist: str
    artist_ids: frozenset[int]
    agencies: frozenset[str]
    duration: int

    @property
    def key(self) -> str:
        return normalize(self.title)


def normalize(value: str) -> str:
    return re.sub(r'[\s\W_]+', '', (value or '').casefold())


_cache: tuple[float, list[Song]] | None = None
_lock = Lock()


def load(session, now: float | None = None) -> list[Song]:
    global _cache
    now = time.monotonic() if now is None else now
    with _lock:
        if _cache and now - _cache[0] < TTL_SECONDS:
            return _cache[1]
    items = CatalogRead(session).explore_songs(kind='original', agency='all', q='', order='name', offset=0,
                                               limit=1_000_000, published_only=True, mv_only=True)['items']
    durations = quiz_repository.public_video_durations(
        session, sorted({i['youtube_video_id'] for i in items if i.get('youtube_video_id')}))
    by_name: dict[str, list[tuple[int, str | None]]] = {}
    for artist_id, name, agency in session.execute(text('''SELECT a.id,a.name_native,g.name_native FROM artists a
            LEFT JOIN agencies g ON g.id=a.agency_id AND g.archived_at IS NULL WHERE a.archived_at IS NULL''')):
        by_name.setdefault(name, []).append((artist_id, agency))
    songs, seen = [], set()
    for item in items:
        video_id, title = item.get('youtube_video_id'), (item.get('title') or '').strip()
        duration = durations.get(video_id)
        if not video_id or video_id in seen or not title or not duration or duration < 60:
            continue
        seen.add(video_id)
        names = [name for name in (item.get('artist_name') or '').split(' · ') if name]
        matched = [m for name in names for m in by_name.get(name, [])]
        songs.append(Song(video_id=video_id, recording_id=item.get('recording_id'), title=title, title_ko=(item.get('title_ko') or '').strip() or None,
                          artist=' · '.join(names), artist_ids=frozenset(a for a, _ in matched),
                          agencies=frozenset(g for _, g in matched if g), duration=int(duration)))
    with _lock:
        _cache = (now, songs)
    return songs


def summary(songs: list[Song]) -> dict:
    return dict(total=len(songs), min_songs=MIN_SONGS, agencies=[
        dict(name=name, count=sum(1 for s in songs if name in s.agencies)) for name in SELECTABLE_AGENCIES])


def scoped(songs: list[Song], agencies: list[str]) -> list[Song]:
    return [s for s in songs if not agencies or s.agencies & set(agencies)]


def clip_start(song: Song, listen: int, rng: random.Random) -> int:
    """A start inside the song body: skip the intro and keep the listening window before the outro."""
    latest = song.duration - OUTRO_SECONDS - listen
    if latest <= INTRO_SECONDS:
        return max(0, min(INTRO_SECONDS, song.duration - listen))
    # Mostly the first half, where the hook usually is, sometimes later.
    upper = INTRO_SECONDS + (latest - INTRO_SECONDS) * (0.6 if rng.random() < 0.75 else 1.0)
    return int(rng.uniform(INTRO_SECONDS, upper))


def distractors(answer: Song, candidates: list[Song], rng: random.Random, count: int = 3) -> list[Song]:
    """Same singer first, then same agency, then anyone; titles never repeat the answer or each other."""
    used = {answer.key}
    groups = [
        [s for s in candidates if s.artist_ids & answer.artist_ids],
        [s for s in candidates if s.agencies & answer.agencies],
        list(candidates),
    ]
    picked: list[Song] = []
    for group in groups:
        rng.shuffle(group)
        for song in group:
            if len(picked) == count:
                return picked
            if song.key and song.key not in used:
                used.add(song.key)
                picked.append(song)
    return picked


def draw(songs: list[Song], *, count: int, listen: int, rng: random.Random) -> list[dict]:
    """Questions with four shuffled options; one MV per title, singers spread as evenly as possible."""
    by_title: dict[str, Song] = {}
    for song in rng.sample(songs, len(songs)):
        by_title.setdefault(song.key, song)
    unique = list(by_title.values())
    if len(unique) < MIN_SONGS:
        raise ValueError('not_enough_songs')
    # Round-robin over singers so one prolific singer does not fill the round.
    by_artist: dict[str, list[Song]] = {}
    for song in unique:
        by_artist.setdefault(song.artist, []).append(song)
    queues = list(by_artist.values())
    rng.shuffle(queues)
    answers: list[Song] = []
    while len(answers) < min(count, len(unique)):
        for queue in queues:
            if queue and len(answers) < count:
                answers.append(queue.pop())
    rng.shuffle(answers)
    questions = []
    for answer in answers:
        options = [answer, *distractors(answer, unique, rng)]
        rng.shuffle(options)
        questions.append(dict(
            video_id=answer.video_id,
            clip_start=clip_start(answer, listen, rng),
            listen_seconds=min(listen, answer.duration),
            correct=options.index(answer),
            options=[dict(title=o.title, title_ko=o.title_ko, artist=o.artist) for o in options],
            song=dict(title=answer.title, title_ko=answer.title_ko, artist=answer.artist, video_id=answer.video_id),
        ))
    return questions
