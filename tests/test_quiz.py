import random

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routers import quiz as router_module
from app.db.catalog_session import get_catalog_session
from app.services import quiz


def test_axis_catalog_is_valid_and_unique():
    items = quiz.axis_catalog()
    assert len(items) >= 150
    assert all(len(item.type) == 4 for item in items.values())


def test_song_vector_and_type_code():
    assert quiz.song_vector('CMJR') == [-1, 1, 1, -1]
    assert quiz.song_vector('U-AE') == [1, None, -1, 1]
    assert quiz.type_code([-0.2, 0.5, 0.0, -1]) == 'CMJR'
    assert quiz.type_code([1, -1, -1, 1]) == 'UBAE'


def test_profiles_are_relative_to_other_artists():
    codes = {1: 'CMJR', 2: 'UBAE'}
    counts = [(10, 1, 40), (10, 2, 10),   # mostly calm ballads
              (11, 1, 10), (11, 2, 40),   # mostly upbeat
              (12, 1, 25), (12, 2, 25),
              (13, 2, 5)]                 # too few performances to profile
    profiles, totals = quiz.build_profiles(counts, codes, min_labeled=30)
    assert set(profiles) == {10, 11, 12} and totals[13] == 5
    assert profiles[10][0] < 0 < profiles[11][0] and abs(profiles[12][0]) < 1e-9
    assert all(-1 <= value <= 1 for profile in profiles.values() for value in profile)


def test_similarity_bounds():
    assert quiz.similarity([1, 1, 1, 1], [0.5, 0.5, 0.5, 0.5]) == 1
    assert quiz.similarity([1, 1, 1, 1], [-1, -1, -1, -1]) == 0
    assert quiz.similarity([1, 0, 0, 0], [0, 0, 0, 0]) == 0.5


def test_hard_distractors_prefer_same_song_then_agency():
    pool = [dict(id=i, agency='A' if i < 5 else 'B') for i in range(1, 10)]
    answer = pool[0]
    hard = quiz.choose_distractors(answer, pool, 'hard', {7, 8}, random.Random(1))
    assert len(hard) == 3 and {7, 8} <= {a['id'] for a in hard} and answer not in hard
    normal = quiz.choose_distractors(answer, pool, 'normal', {7, 8}, random.Random(1))
    assert all(a['agency'] == 'A' for a in normal)
    easy = quiz.choose_distractors(answer, pool, 'easy', set(), random.Random(1))
    assert len({a['id'] for a in easy}) == 3


def client(monkeypatch, **fakes):
    for name, fake in fakes.items():
        monkeypatch.setattr(router_module.service, name, fake)
    app = FastAPI()
    app.include_router(router_module.router, prefix='/api')
    app.dependency_overrides[get_catalog_session] = lambda: None
    return TestClient(app)


def test_routes_validate_scores_and_report_small_pools(monkeypatch):
    def fail(*args, **kwargs):
        raise quiz.QuizUnavailable('not_enough_artists')

    api = client(monkeypatch, singer_round=fail)
    assert api.get('/api/quiz/taste/result', params=dict(energy=2, mood=0, origin=0, sound=0)).status_code == 422
    assert api.get('/api/quiz/singer/round', params=dict(difficulty='extreme')).status_code == 422
    response = api.get('/api/quiz/singer/round', params=dict(agency='Tiny'))
    assert response.status_code == 422 and response.json()['detail'] == 'not_enough_artists'


def test_round_route_returns_questions(monkeypatch):
    artist = dict(id=1, name='A', name_ko=None, avatar_url=None, agency=None)
    question = dict(performance_id=5, archive_id=6, video_id='abcdefghijk', start_seconds=60, end_seconds=None,
                    broadcast_at=None, song=dict(id=3, title='Song'), choices=[artist, {**artist, 'id': 2}],
                    answer_id=1)
    seen = {}

    def fake(session, **kwargs):
        seen.update(kwargs)
        return dict(difficulty=kwargs['difficulty'], questions=[question])

    response = client(monkeypatch, singer_round=fake).get(
        '/api/quiz/singer/round', params=[('difficulty', 'hard'), ('agency', 'X'), ('agency', 'Y')])
    assert response.status_code == 200 and response.json()['questions'][0]['answer_id'] == 1
    assert seen == dict(difficulty='hard', count=10, agencies=['X', 'Y'])
