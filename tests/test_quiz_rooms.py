"""Multiplayer title quiz rooms (beta): fixture songs only, no database or YouTube."""
import asyncio
import random

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.api.routers import quiz_rooms as router_module
from app.services import quiz_room_pool as pool
from app.services import quiz_rooms
from app.services.quiz_rooms import Hub, RoomError


def song(n, artist='A', agency='KAMITSUBAKI', duration=240):
    return pool.Song(video_id=f'vid{n:08d}', recording_id=n, title=f'Song {n}', title_ko=None, artist=artist,
                     artist_ids=frozenset({hash(artist) % 1000}), agencies=frozenset({agency}), duration=duration)


SONGS = [song(i, artist='A' if i % 2 else 'B') for i in range(12)] + \
        [song(100 + i, artist='C', agency='RK Music') for i in range(3)]


def test_draw_gives_distinct_titled_options_and_clip_inside_song():
    questions = pool.draw(SONGS, count=10, listen=20, rng=random.Random(1))
    assert len(questions) == 10
    assert len({q['video_id'] for q in questions}) == 10
    for q in questions:
        titles = [o['title'] for o in q['options']]
        assert len(titles) == 4 and len(set(titles)) == 4
        assert q['options'][q['correct']]['title'] == q['song']['title']
        assert pool.INTRO_SECONDS <= q['clip_start'] <= 240 - pool.OUTRO_SECONDS - 20


def test_draw_needs_four_titles_and_scope_filters_agencies():
    rk = pool.scoped(SONGS, ['RK Music'])
    assert len(rk) == 3
    with pytest.raises(ValueError):
        pool.draw(rk, count=5, listen=20, rng=random.Random(1))
    assert pool.clip_start(song(1, duration=40), 30, random.Random(1)) == 10  # short MV: as late as fits


def test_distractors_prefer_same_singer():
    answer = SONGS[1]
    picked = pool.distractors(answer, SONGS, random.Random(3))
    assert all(p.artist == answer.artist for p in picked)


class Inbox:
    def __init__(self):
        self.messages = []

    async def __call__(self, message):
        self.messages.append(message)

    def last(self, kind='room'):
        return next(m for m in reversed(self.messages) if m['type'] == kind)


async def songs():
    return SONGS


def run(coro):
    return asyncio.run(coro)


def test_room_game_flow_scores_and_ranks(monkeypatch):
    monkeypatch.setattr(quiz_rooms, 'LEAD_MS', 0)

    async def scenario():
        hub = Hub(songs, rng=random.Random(5))
        host_inbox, guest_inbox = Inbox(), Inbox()
        room, host = await hub.create('호스트', host_inbox)
        assert host_inbox.messages[0]['type'] == 'welcome' and len(room.code) == quiz_rooms.CODE_LENGTH
        _, guest = await hub.join(room.code.lower(), '게스트', None, guest_inbox)
        with pytest.raises(RoomError) as denied:
            await hub.start(room, guest)
        assert denied.value.code == 'not_host'
        await hub.update_settings(room, host, dict(count=5, listen_seconds=15, agencies=[]))
        await hub.start(room, host)
        snap = guest_inbox.last()['room']
        assert snap['state'] == 'question' and snap['total'] == 5 and 'correct' not in snap['question']
        for index in range(5):
            correct = room.question['correct']
            await hub.answer(room, host, dict(index=index, choice=correct))
            await hub.answer(room, host, dict(index=index, choice=(correct + 1) % 4))  # second answer ignored
            assert room.state == 'question'
            await hub.answer(room, guest, dict(index=index, choice=(correct + 1) % 4))
            assert room.state == 'reveal'  # everyone answered
            reveal = guest_inbox.last()['room']['reveal']
            assert reveal['correct'] == correct and len(reveal['results']) == 2
            await hub.next(room, host)
        final = host_inbox.last()['room']
        assert final['state'] == 'finished'
        assert [r['name'] for r in final['ranking']] == ['호스트', '게스트']
        assert final['ranking'][0]['correct'] == 5 and final['ranking'][1]['score'] == 0
        assert 5 * quiz_rooms.BASE_POINTS <= final['ranking'][0]['score'] <= 5 * (quiz_rooms.BASE_POINTS + quiz_rooms.SPEED_POINTS)
        if room.timer:
            room.timer.cancel()
    run(scenario())


def test_join_rules_reconnect_and_host_handover(monkeypatch):
    monkeypatch.setattr(quiz_rooms, 'MAX_PLAYERS', 2)

    async def scenario():
        hub = Hub(songs)
        a, b = Inbox(), Inbox()
        room, host = await hub.create('a', a)
        with pytest.raises(RoomError) as taken:
            await hub.join(room.code, 'a', None, Inbox())
        assert taken.value.code == 'name_taken'
        _, guest = await hub.join(room.code, 'b', None, b)
        with pytest.raises(RoomError) as full:
            await hub.join(room.code, 'c', None, Inbox())
        assert full.value.code == 'room_full'
        with pytest.raises(RoomError) as missing:
            await hub.join('ZZZZZ', 'c', None, Inbox())
        assert missing.value.code == 'room_not_found'
        # Reconnect with the token keeps the same player.
        b2 = Inbox()
        _, again = await hub.join(room.code, 'ignored', guest.token, b2)
        assert again is guest and guest.send is b2
        await hub.leave(room, guest, b)  # stale socket: nothing happens
        assert guest.id in room.players
        # The host leaves the lobby: the guest becomes host.
        await hub.leave(room, host, a)
        assert room.host == guest.id and host.id not in room.players
        await hub.leave(room, guest, b2)
        assert room.code not in hub.rooms
    run(scenario())


def test_answer_validation_and_timeout_reveal(monkeypatch):
    monkeypatch.setattr(quiz_rooms, 'LEAD_MS', 0)
    monkeypatch.setattr(quiz_rooms, 'GRACE_MS', 0)

    async def scenario():
        hub = Hub(songs)
        inbox = Inbox()
        room, host = await hub.create('a', inbox)
        _, guest = await hub.join(room.code, 'b', None, Inbox())
        await hub.update_settings(room, host, dict(count=5, listen_seconds=15, agencies=['KAMITSUBAKI']))
        with pytest.raises(RoomError):
            await hub.update_settings(room, host, dict(count=7))
        await hub.start(room, host)
        with pytest.raises(RoomError):
            await hub.answer(room, host, dict(index=0, choice=9))
        with pytest.raises(RoomError):
            await hub.answer(room, host, dict(index=3, choice=0))
        with pytest.raises(RoomError):
            await hub.next(room, host)
        # Only the host answers; the round closes when its timer fires.
        await hub.answer(room, host, dict(index=0, choice=0))
        assert room.state == 'question'
        await hub._reveal(room, 0)
        assert room.state == 'reveal'
        room.timer.cancel()
    run(scenario())


def test_start_without_enough_songs_returns_to_lobby():
    async def few():
        return SONGS[12:]

    async def scenario():
        hub = Hub(few)
        room, host = await hub.create('a', Inbox())
        with pytest.raises(RoomError) as error:
            await hub.start(room, host)
        assert error.value.code == 'not_enough_songs' and room.state == 'lobby'
    run(scenario())


def test_rooms_are_closed_unless_enabled(monkeypatch):
    monkeypatch.setattr(router_module.settings, 'quiz_rooms_enabled', False)
    app = FastAPI()
    app.include_router(router_module.router, prefix='/api')
    client = TestClient(app)
    with pytest.raises(Exception):
        with client.websocket_connect('/api/quiz/rooms/ws') as denied:
            denied.receive_json()


def test_websocket_create_join_and_api_key(monkeypatch):
    monkeypatch.setattr(router_module, 'hub', Hub(songs))
    monkeypatch.setattr(router_module.settings, 'quiz_rooms_enabled', True)
    monkeypatch.setattr(router_module.settings, 'api_key', None)
    app = FastAPI()
    app.include_router(router_module.router, prefix='/api')
    client = TestClient(app)
    with client.websocket_connect('/api/quiz/rooms/ws') as host:
        host.send_json(dict(type='start'))
        assert host.receive_json()['code'] == 'not_joined'
        host.send_text('x' * 3000)
        assert host.receive_json()['code'] == 'too_large'
        host.send_json(dict(type='create', name='호스트'))
        welcome = host.receive_json()
        assert welcome['type'] == 'welcome' and welcome['room']['host'] == welcome['you']['id']
        with client.websocket_connect('/api/quiz/rooms/ws') as guest:
            guest.send_json(dict(type='join', code=welcome['room']['code'], name='게스트'))
            assert guest.receive_json()['type'] == 'welcome'
            assert [p['name'] for p in host.receive_json()['room']['players']] == ['호스트', '게스트']
    monkeypatch.setattr(router_module.settings, 'api_key', 'secret')
    with pytest.raises(Exception):
        with client.websocket_connect('/api/quiz/rooms/ws') as denied:
            denied.receive_json()
    with client.websocket_connect('/api/quiz/rooms/ws', headers={'X-API-Key': 'secret'}) as allowed:
        allowed.send_json(dict(type='ping'))
        assert allowed.receive_json()['type'] == 'pong'
