"""Multiplayer original-song title quiz rooms over WebSocket (beta, 2026-12-01).

Rooms live in this process's memory only: the API runs as one uvicorn process (`python -m app.runtime`),
so every player of a room reaches the same hub. Nothing is stored in the database and rooms disappear
on restart. Players are nicknames with a reconnect token; there are no accounts.

Flow: lobby -> question (everyone plays the same clip from `play_at`) -> reveal -> ... -> finished.
The host changes settings, starts and moves to the next question; any later player becomes host when
the host leaves. Answers are judged on the server and faster correct answers score more.

The question carries the YouTube video ID so browsers can play it, so a player who opens developer
tools can find the answer. That is acceptable for a friends-only beta, not for public rankings.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import random
import secrets
import time
from typing import Any, Awaitable, Callable

from app.services import quiz_room_pool as pool

MAX_PLAYERS = 8
MAX_ROOMS = 100
NAME_MAX = 12
CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # no 0/O, 1/I
CODE_LENGTH = 5
COUNTS = (5, 10, 15, 20)
LISTEN = (15, 20, 30)
LEAD_MS = 4000          # time to load the player before everyone starts together
GRACE_MS = 1500         # late answers allowed for network delay
AUTO_NEXT_SECONDS = 15  # reveal moves on by itself if the host does not
IDLE_SECONDS = 30 * 60  # a room nobody is connected to is dropped after this
BASE_POINTS, SPEED_POINTS = 500, 500

Send = Callable[[dict], Awaitable[None]]


class RoomError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def now_ms() -> int:
    return int(time.time() * 1000)


@dataclass
class Player:
    id: str
    token: str
    name: str
    score: int = 0
    send: Send | None = None
    joined: int = field(default_factory=now_ms)
    answers: dict[int, dict] = field(default_factory=dict)

    @property
    def connected(self) -> bool:
        return self.send is not None


@dataclass
class Room:
    code: str
    host: str
    count: int = 10
    listen: int = 20
    agencies: list[str] = field(default_factory=list)
    players: dict[str, Player] = field(default_factory=dict)
    state: str = 'lobby'  # lobby | loading | question | reveal | finished
    questions: list[dict] = field(default_factory=list)
    index: int = -1
    play_at: int = 0
    timer: asyncio.Task | None = None
    last_active: float = field(default_factory=time.monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def question(self) -> dict | None:
        return self.questions[self.index] if 0 <= self.index < len(self.questions) else None

    def settings(self) -> dict:
        return dict(count=self.count, listen_seconds=self.listen, agencies=self.agencies)


def clean_name(value: Any) -> str:
    name = ' '.join(str(value or '').split())[:NAME_MAX]
    if not name:
        raise RoomError('invalid_name', '닉네임을 입력해 주세요.')
    return name


class Hub:
    def __init__(self, songs_loader: Callable[[], Awaitable[list[pool.Song]]], rng: random.Random | None = None):
        self.rooms: dict[str, Room] = {}
        self.load_songs = songs_loader
        self.rng = rng or random.Random()

    # ---- membership ---------------------------------------------------------------------------
    def _new_code(self) -> str:
        for _ in range(100):
            code = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in self.rooms:
                return code
        raise RoomError('busy', '방을 만들 수 없어요. 잠시 후 다시 시도해 주세요.')

    def prune(self) -> None:
        cutoff = time.monotonic() - IDLE_SECONDS
        for code, room in list(self.rooms.items()):
            if room.last_active < cutoff and not any(p.connected for p in room.players.values()):
                if room.timer:
                    room.timer.cancel()
                del self.rooms[code]

    async def create(self, name: Any, send: Send) -> tuple[Room, Player]:
        self.prune()
        if len(self.rooms) >= MAX_ROOMS:
            raise RoomError('busy', '지금은 방이 너무 많아요. 잠시 후 다시 시도해 주세요.')
        player = Player(id=secrets.token_hex(4), token=secrets.token_urlsafe(16), name=clean_name(name), send=send)
        room = Room(code=self._new_code(), host=player.id, players={player.id: player})
        self.rooms[room.code] = room
        await self._welcome(room, player)
        return room, player

    async def join(self, code: Any, name: Any, token: Any, send: Send) -> tuple[Room, Player]:
        room = self.rooms.get(str(code or '').strip().upper())
        if room is None:
            raise RoomError('room_not_found', '방을 찾을 수 없어요. 방 코드를 확인해 주세요.')
        async with room.lock:
            player = next((p for p in room.players.values() if token and secrets.compare_digest(p.token, str(token))), None)
            if player is not None:  # reconnect: keep score and answers
                old, player.send = player.send, send
                if old is not None:
                    asyncio.create_task(self._safe(old, dict(type='error', code='replaced',
                                                             message='다른 창에서 다시 접속했어요.')))
            else:
                name = clean_name(name)
                if len(room.players) >= MAX_PLAYERS:
                    raise RoomError('room_full', f'방이 가득 찼어요(최대 {MAX_PLAYERS}명).')
                if any(p.name == name for p in room.players.values()):
                    raise RoomError('name_taken', '이미 같은 닉네임이 있어요.')
                player = Player(id=secrets.token_hex(4), token=secrets.token_urlsafe(16), name=name, send=send)
                room.players[player.id] = player
            room.last_active = time.monotonic()
            if room.host not in room.players or not room.players[room.host].connected:
                room.host = player.id
        await self._welcome(room, player)
        await self.broadcast_room(room)
        return room, player

    async def leave(self, room: Room, player: Player, send: Send) -> None:
        """A socket closed. In the lobby the player leaves; during a game they can reconnect."""
        async with room.lock:
            if player.send is not send:
                return  # already replaced by a newer connection
            player.send = None
            room.last_active = time.monotonic()
            if room.state in ('lobby', 'finished'):
                room.players.pop(player.id, None)
            if room.host == player.id or room.host not in room.players:
                connected = sorted((p for p in room.players.values() if p.connected), key=lambda p: p.joined)
                if connected:
                    room.host = connected[0].id
            if not room.players:
                if room.timer:
                    room.timer.cancel()
                self.rooms.pop(room.code, None)
                return
        await self.broadcast_room(room)
        if room.state == 'question':
            await self._maybe_close(room, room.index)

    # ---- host actions -------------------------------------------------------------------------
    def _require_host(self, room: Room, player: Player) -> None:
        if room.host != player.id:
            raise RoomError('not_host', '방장만 할 수 있어요.')

    async def update_settings(self, room: Room, player: Player, data: dict) -> None:
        self._require_host(room, player)
        if room.state not in ('lobby', 'finished'):
            raise RoomError('in_game', '게임 중에는 설정을 바꿀 수 없어요.')
        count, listen = data.get('count', room.count), data.get('listen_seconds', room.listen)
        agencies = data.get('agencies', room.agencies)
        if count not in COUNTS or listen not in LISTEN or not isinstance(agencies, list) or \
                any(a not in pool.SELECTABLE_AGENCIES for a in agencies):
            raise RoomError('invalid_settings', '설정 값을 확인해 주세요.')
        room.count, room.listen, room.agencies = count, listen, sorted(set(agencies))
        await self.broadcast_room(room)

    async def start(self, room: Room, player: Player) -> None:
        self._require_host(room, player)
        if room.state not in ('lobby', 'finished'):
            raise RoomError('in_game', '이미 게임 중이에요.')
        room.state = 'loading'
        await self.broadcast_room(room)
        try:
            songs = pool.scoped(await self.load_songs(), room.agencies)
            questions = pool.draw(songs, count=room.count, listen=room.listen, rng=self.rng)
        except Exception as exc:
            room.state = 'lobby'
            await self.broadcast_room(room)
            if isinstance(exc, ValueError):
                raise RoomError('not_enough_songs', '고른 범위에 곡이 부족해요.') from exc
            raise RoomError('pool_unavailable', '곡 목록을 불러오지 못했어요. 잠시 후 다시 시도해 주세요.') from exc
        async with room.lock:
            room.questions, room.index = questions, -1
            for p in room.players.values():
                p.score, p.answers = 0, {}
        await self._next_question(room)

    async def next(self, room: Room, player: Player) -> None:
        self._require_host(room, player)
        if room.state != 'reveal':
            raise RoomError('not_reveal', '정답 공개 뒤에 넘어갈 수 있어요.')
        await self._next_question(room)

    # ---- game loop ----------------------------------------------------------------------------
    def _schedule(self, room: Room, delay: float, action: Callable[[], Awaitable[None]]) -> None:
        if room.timer and room.timer is not asyncio.current_task():
            room.timer.cancel()

        async def run():
            await asyncio.sleep(delay)
            await action()
        room.timer = asyncio.create_task(run())

    async def _next_question(self, room: Room) -> None:
        async with room.lock:
            if room.index + 1 >= len(room.questions):
                room.state = 'finished'
                room.index = len(room.questions)
                if room.timer and room.timer is not asyncio.current_task():
                    room.timer.cancel()
            else:
                room.index += 1
                room.state = 'question'
                room.play_at = now_ms() + LEAD_MS
                index = room.index
                question = room.question
                deadline = (LEAD_MS + question['listen_seconds'] * 1000 + GRACE_MS) / 1000
                self._schedule(room, deadline, lambda: self._reveal(room, index))
        room.last_active = time.monotonic()
        await self.broadcast_room(room)

    async def answer(self, room: Room, player: Player, data: dict) -> None:
        index, choice = data.get('index'), data.get('choice')
        async with room.lock:
            question = room.question
            if room.state != 'question' or index != room.index or question is None:
                raise RoomError('closed', '이미 끝난 문제예요.')
            if not isinstance(choice, int) or not 0 <= choice < len(question['options']):
                raise RoomError('invalid_answer', '보기를 다시 골라 주세요.')
            if index in player.answers:
                return
            elapsed = max(0, now_ms() - room.play_at)
            limit = question['listen_seconds'] * 1000
            if elapsed > limit + GRACE_MS:
                raise RoomError('closed', '시간이 지났어요.')
            correct = choice == question['correct']
            points = BASE_POINTS + round(SPEED_POINTS * max(0.0, 1 - elapsed / limit)) if correct else 0
            player.answers[index] = dict(choice=choice, correct=correct, points=points, ms=elapsed)
        await self.broadcast_room(room)
        await self._maybe_close(room, index)

    async def _maybe_close(self, room: Room, index: int) -> None:
        active = [p for p in room.players.values() if p.connected]
        if room.state == 'question' and room.index == index and active and all(index in p.answers for p in active):
            await self._reveal(room, index)

    async def _reveal(self, room: Room, index: int) -> None:
        async with room.lock:
            if room.state != 'question' or room.index != index:
                return
            room.state = 'reveal'
            for p in room.players.values():
                p.score += p.answers.get(index, {}).get('points', 0)
            self._schedule(room, AUTO_NEXT_SECONDS, lambda: self._auto_next(room, index))
        await self.broadcast_room(room)

    async def _auto_next(self, room: Room, index: int) -> None:
        if room.state == 'reveal' and room.index == index:
            await self._next_question(room)

    # ---- messages -----------------------------------------------------------------------------
    def snapshot(self, room: Room, viewer: Player | None = None) -> dict:
        question = room.question
        players = sorted(room.players.values(), key=lambda p: p.joined)
        data: dict[str, Any] = dict(
            code=room.code, state=room.state, host=room.host, settings=room.settings(),
            index=room.index, total=len(room.questions), server_now=now_ms(),
            players=[dict(id=p.id, name=p.name, score=p.score, connected=p.connected,
                          answered=room.state in ('question', 'reveal') and room.index in p.answers)
                     for p in players],
        )
        if question is not None and room.state in ('question', 'reveal'):
            data['question'] = dict(
                index=room.index, video_id=question['video_id'], clip_start=question['clip_start'],
                listen_seconds=question['listen_seconds'], play_at=room.play_at,
                options=question['options'],
                my_choice=(viewer.answers.get(room.index) or {}).get('choice') if viewer else None,
            )
        if question is not None and room.state == 'reveal':
            data['reveal'] = dict(
                correct=question['correct'], song=question['song'],
                results=[dict(player=p.id, **{k: v for k, v in p.answers[room.index].items() if k != 'ms'},
                              seconds=round(p.answers[room.index]['ms'] / 1000, 1))
                         for p in players if room.index in p.answers],
            )
        if room.state == 'finished':
            ranked = sorted(players, key=lambda p: (-p.score, p.joined))
            data['ranking'] = [dict(player=p.id, name=p.name, score=p.score,
                                    correct=sum(1 for a in p.answers.values() if a['correct'])) for p in ranked]
        return data

    @staticmethod
    async def _safe(send: Send, message: dict) -> bool:
        try:
            await send(message)
            return True
        except Exception:
            return False

    async def _welcome(self, room: Room, player: Player) -> None:
        if player.send:
            await self._safe(player.send, dict(type='welcome', you=dict(id=player.id, token=player.token),
                                               room=self.snapshot(room, player)))

    async def broadcast_room(self, room: Room) -> None:
        for player in list(room.players.values()):
            if player.send:
                await self._safe(player.send, dict(type='room', room=self.snapshot(room, player)))
