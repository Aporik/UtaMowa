"""Quiz logic: taste-type matching and listening-quiz rounds. Reads only; no writes or provider calls.

Taste profiles use the editorial axis list in ``app/resources/quiz/taste_song_axes.json`` (quiz only,
separate from the published music tags). An artist's profile is how far their solo setlist leans
toward each pole compared with the other analysed artists, so a population that sings mostly
ballads does not make every artist look "calm".
"""
from collections import defaultdict
from functools import lru_cache
import logging
import math
from pathlib import Path
import random
from threading import Lock
import time

from app.repositories import quiz as repository
from app.schemas.quiz import AXES, TasteAxesCatalog

CATALOG = Path(__file__).resolve().parents[1] / 'resources/quiz/taste_song_axes.json'
TTL_SECONDS = 600
MIN_LABELED_PERFORMANCES = 30  # an artist needs this many solo performances of listed songs
SINGER_MIN_PERFORMANCES = 20
ARTIST_MATCHES = 3
TYPE_SONGS = 8
logger = logging.getLogger(__name__)
_cache: dict[str, tuple[float, object]] = {}
_lock = Lock()


class QuizUnavailable(RuntimeError):
    """The quiz cannot be built from the current data (e.g. too few artists in scope)."""


@lru_cache(maxsize=2)
def _load(path: str, modified: int):
    return TasteAxesCatalog.model_validate_json(Path(path).read_text(encoding='utf-8')).items


def axis_catalog():
    return {item.song_id: item for item in _load(str(CATALOG), CATALOG.stat().st_mtime_ns)}


def _cached(key, build):
    with _lock:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < TTL_SECONDS:
            return hit[1]
    value = build()
    with _lock:
        _cache[key] = (time.monotonic(), value)
    return value


def song_vector(code: str) -> list[int | None]:
    """'CMJR' → [-1, 1, 1, -1]; '-' leaves an axis unknown."""
    return [-1 if letter == neg else 1 if letter == pos else None
            for letter, (neg, pos) in zip(code, AXES.values())]


def type_code(scores: list[float]) -> str:
    return ''.join(pos if score >= 0 else neg for score, (neg, pos) in zip(scores, AXES.values()))


def build_profiles(counts, codes, min_labeled=MIN_LABELED_PERFORMANCES):
    """Relative 4-axis leaning per artist in [-1, 1] from (artist, song, n) counts."""
    sums = defaultdict(lambda: [[0.0, 0] for _ in AXES])
    totals = defaultdict(int)
    for artist_id, song_id, n in counts:
        vector = song_vector(codes[song_id])
        totals[artist_id] += n
        for axis, value in enumerate(vector):
            if value is not None:
                sums[artist_id][axis][0] += value * n
                sums[artist_id][axis][1] += n
    means = {artist: [total / count if count else 0.0 for total, count in axes]
             for artist, axes in sums.items() if totals[artist] >= min_labeled}
    if not means:
        return {}, totals
    profiles = {artist: [0.0] * len(AXES) for artist in means}
    for axis in range(len(AXES)):
        values = [m[axis] for m in means.values()]
        mean = sum(values) / len(values)
        spread = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)) or 1.0
        for artist, m in means.items():
            profiles[artist][axis] = max(-1.0, min(1.0, (m[axis] - mean) / (1.5 * spread)))
    return profiles, totals


def similarity(user: list[float], profile: list[float]) -> float:
    """Cosine similarity mapped to 0..1 (0.5 when either side has no leaning)."""
    dot = sum(u * p for u, p in zip(user, profile))
    norm = math.sqrt(sum(u * u for u in user)) * math.sqrt(sum(p * p for p in profile))
    return 0.5 if norm == 0 else round((1 + dot / norm) / 2, 4)


def matched_axes(code: str, user_code: str) -> int:
    return sum(letter == mine for letter, mine in zip(code, user_code))


def _taste_data(session):
    codes = {song_id: item.type for song_id, item in axis_catalog().items()}
    counts = repository.artist_song_counts(session, codes)
    songs = repository.songs(session, codes)
    # Ignore entries whose title guard no longer matches the catalog row.
    valid = {song_id for song_id, item in axis_catalog().items()
             if songs.get(song_id, {}).get('title') == item.title}
    if len(valid) != len(codes):
        logger.warning('Quiz axis list has %d entries that no longer match songs', len(codes) - len(valid))
    counts = [(a, s, n) for a, s, n in counts if s in valid]
    profiles, totals = build_profiles(counts, codes)
    by_artist = defaultdict(dict)
    song_totals, song_singers = defaultdict(int), defaultdict(int)
    for artist_id, song_id, n in counts:
        by_artist[artist_id][song_id] = n
        song_totals[song_id] += n
        song_singers[song_id] += 1
    return dict(codes=codes, songs=songs, valid=valid, profiles=profiles, totals=totals,
                by_artist=dict(by_artist), song_totals=dict(song_totals), song_singers=dict(song_singers),
                artists=repository.artists(session, profiles))


def taste_data(session):
    return _cached('taste', lambda: _taste_data(session))


def _song(data, song_id, user_code, clip=None):
    song = data['songs'][song_id]
    code = data['codes'][song_id]
    return dict(song_id=song_id, title=song['title'], title_ko=song['title_ko'],
                original_artist=song['original_artist'], type=code, matched_axes=matched_axes(code, user_code),
                performance_count=data['song_totals'].get(song_id, 0),
                singer_count=data['song_singers'].get(song_id, 0), clip=clip)


def taste_result(session, scores: list[float]):
    data = taste_data(session)
    user_code = type_code(scores)
    ranked = sorted(data['profiles'].items(), key=lambda item: (-similarity(scores, item[1]), item[0]))
    top = ranked[:ARTIST_MATCHES]
    # Representative song: the artist's most-sung listed song closest to the user's type.
    picks = {}
    for artist_id, _ in top:
        sung = data['by_artist'].get(artist_id, {})
        if sung:
            picks[artist_id] = max(sung, key=lambda s: (matched_axes(data['codes'][s], user_code), sung[s], -s))
    type_songs = sorted((s for s in data['valid'] if data['song_totals'].get(s)),
                        key=lambda s: (-matched_axes(data['codes'][s], user_code), -data['song_totals'][s], s))
    type_songs = [s for s in type_songs if matched_axes(data['codes'][s], user_code) >= 3][:TYPE_SONGS]
    # Song list clips come from the best-matching singers who sang the song, else its latest public one.
    clip_pairs = {(a, s) for a, s in picks.items()}
    candidates = {song_id: [a for a, _ in ranked if song_id in data['by_artist'].get(a, {})][:5]
                  for song_id in type_songs}
    clip_pairs |= {(a, s) for s, singers in candidates.items() for a in singers}
    clips = repository.latest_clips(session, sorted(clip_pairs))
    song_clips = {s: next((clips[(a, s)] for a in singers if (a, s) in clips), None)
                  for s, singers in candidates.items()}
    fallback = repository.latest_song_clips(session, [s for s, row in song_clips.items() if row is None])
    song_clips = {s: row or fallback.get(s) for s, row in song_clips.items()}
    singer_names = repository.artists(session, {row['artist_id'] for row in song_clips.values() if row})

    def clip(row):
        if not row:
            return None
        singer = singer_names.get(row['artist_id']) or data['artists'].get(row['artist_id']) or {}
        return dict(archive_id=row['archive_id'], video_id=row['video_id'], start_seconds=row['start_seconds'],
                    artist_id=row['artist_id'], artist_name=singer.get('name'), artist_name_ko=singer.get('name_ko'))

    artists = []
    for artist_id, profile in top:
        info = data['artists'].get(artist_id, {})
        song_id = picks.get(artist_id)
        artists.append(dict(id=artist_id, name=info.get('name') or '', name_ko=info.get('name_ko'),
                            avatar_url=info.get('avatar_url'), agency=info.get('agency'),
                            similarity=similarity(scores, profile),
                            profile=dict(zip(AXES, (round(v, 3) for v in profile))),
                            labeled_performances=data['totals'][artist_id],
                            song=song_id and _song(data, song_id, user_code, clip(clips.get((artist_id, song_id))))))
    songs = [_song(data, s, user_code, clip(song_clips[s])) for s in type_songs]
    return dict(type_code=user_code, scores=dict(zip(AXES, scores)), artists=artists, songs=songs,
                analyzed_artists=len(data['profiles']), analyzed_songs=len(data['valid']))


# ---- "Who sang it?" -------------------------------------------------------------------------

def singer_pool(session):
    def build():
        rows = repository.singer_pool(session, SINGER_MIN_PERFORMANCES)
        info = repository.artists(session, [row['id'] for row in rows])
        return [dict(info[row['id']], performances=row['n']) for row in rows if row['id'] in info]
    return _cached('singer-pool', build)


def pool_summary(session):
    pool = singer_pool(session)
    agencies = defaultdict(int)
    for artist in pool:
        if artist['agency']:
            agencies[artist['agency']] += 1
    return dict(artist_count=len(pool), min_performances=SINGER_MIN_PERFORMANCES,
                agencies=[dict(name=name, artist_count=n) for name, n in
                          sorted(agencies.items(), key=lambda item: (-item[1], item[0]))])


def _public(artist):
    return {key: artist[key] for key in ('id', 'name', 'name_ko', 'avatar_url', 'agency')}


def choose_distractors(answer, pool, difficulty, song_singers, rng, size=3):
    """Pick wrong choices: hard prefers others who sang the same song, normal the same agency."""
    others = [artist for artist in pool if artist['id'] != answer['id']]
    rng.shuffle(others)
    tiers = []
    if difficulty == 'hard':
        tiers.append([a for a in others if a['id'] in song_singers])
    if difficulty in ('hard', 'normal') and answer['agency']:
        tiers.append([a for a in others if a['agency'] == answer['agency']])
    tiers.append(others)
    chosen = []
    for tier in tiers:
        for artist in tier:
            if len(chosen) == size:
                return chosen
            if artist not in chosen:
                chosen.append(artist)
    return chosen


def singer_round(session, *, difficulty='normal', count=10, agencies=(), rng=None):
    rng = rng or random.Random()
    pool = singer_pool(session)
    if agencies:
        pool = [artist for artist in pool if artist['agency'] in set(agencies)]
    if len(pool) < 4:
        raise QuizUnavailable('not_enough_artists')
    # Spread questions over different singers; repeat singers only when the pool is small.
    answers = rng.sample(pool, min(count, len(pool)))
    while len(answers) < count:
        answers.append(rng.choice(pool))
    # A repeated singer appears twice in the list and gets an independent random pick.
    rows = repository.random_performances(session, [artist['id'] for artist in answers])
    by_artist = defaultdict(list)
    for row in rows:
        by_artist[row['artist_id']].append(row)
    used, picked = set(), []
    for artist in answers:
        candidates = [row for row in by_artist.get(artist['id'], []) if row['performance_id'] not in used]
        if not candidates:
            continue
        row = candidates[0]
        used.add(row['performance_id'])
        picked.append((artist, row))
    singers = repository.song_singers(session, {row['song_id'] for _, row in picked})
    songs = repository.songs(session, {row['song_id'] for _, row in picked})
    questions = []
    for artist, row in picked:
        song = songs.get(row['song_id'])
        if not song:
            continue
        choices = [artist, *choose_distractors(artist, pool, difficulty, singers.get(row['song_id'], set()), rng)]
        rng.shuffle(choices)
        questions.append(dict(
            performance_id=row['performance_id'], archive_id=row['archive_id'], video_id=row['video_id'],
            start_seconds=row['start_seconds'], end_seconds=row['end_seconds'], broadcast_at=row['broadcast_at'],
            song=dict(id=song['id'], title=song['title'], title_ko=song['title_ko'],
                      original_artist=song['original_artist']),
            choices=[_public(choice) for choice in choices], answer_id=artist['id']))
    return dict(difficulty=difficulty, questions=questions)
