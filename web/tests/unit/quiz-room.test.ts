import { afterEach, expect, test, vi } from 'vitest'
import { roomInviteUrl, roomSocketUrl } from '@/api/quiz-room'
import { mergeChat, useQuizRoom } from '@/composables/useQuizRoom'

class FakeSocket {
  static OPEN = 1
  static all: FakeSocket[] = []
  readyState = 0
  sent: Record<string, unknown>[] = []
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  constructor(public url: string) {
    FakeSocket.all.push(this)
  }
  send(data: string) {
    this.sent.push(JSON.parse(data))
  }
  close() {
    this.readyState = 3
    this.onclose?.()
  }
  open() {
    this.readyState = 1
    this.onopen?.()
  }
  receive(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
  drop() {
    this.readyState = 3
    this.onclose?.()
  }
}

const storage = new Map<string, string>()
vi.stubGlobal('WebSocket', FakeSocket)
vi.stubGlobal('sessionStorage', {
  getItem: (key: string) => storage.get(key) ?? null,
  setItem: (key: string, value: string) => storage.set(key, value),
})
afterEach(() => {
  FakeSocket.all = []
  storage.clear()
  vi.useRealTimers()
})

const snapshot = {
  code: 'ABCDE',
  state: 'lobby',
  host: 'p1',
  settings: {
    count: 10,
    listen_seconds: 20,
    agencies: [],
    artists: [],
    mode: 'chat',
    source: 'original',
    target: 'title',
  },
  index: -1,
  total: 0,
  server_now: 0,
  players: [{ id: 'p1', name: '나', score: 0, connected: true, color: 0, answered: false }],
  chat: [] as {
    id: number
    kind: string
    text: string
    at: number
    player: string | null
    name: string | null
  }[],
}
const line = (id: number, text = `말${id}`) => ({
  id,
  kind: 'chat' as const,
  text,
  at: 0,
  player: 'p1',
  name: '나',
})

test('room URLs follow the page origin', () => {
  expect(roomSocketUrl({ protocol: 'https:', host: 'utamowa.example' })).toBe(
    'wss://utamowa.example/api/quiz/rooms/ws',
  )
  expect(roomSocketUrl({ protocol: 'http:', host: 'localhost:5174' })).toBe(
    'ws://localhost:5174/api/quiz/rooms/ws',
  )
  expect(roomInviteUrl('AB2CD', { origin: 'https://utamowa.example' })).toBe(
    'https://utamowa.example/quiz?view=room&room=AB2CD',
  )
})

test('creates a room, keeps the token and rejoins with it after a drop', () => {
  vi.useFakeTimers()
  const room = useQuizRoom(() => 'ws://test/api/quiz/rooms/ws')
  room.create('나')
  const first = FakeSocket.all[0]!
  first.open()
  expect(first.sent[0]).toEqual({ type: 'create', name: '나' })
  expect(first.sent[1]).toEqual({ type: 'ping' })
  first.receive({ type: 'welcome', you: { id: 'p1', token: 'secret' }, room: snapshot })
  expect(room.me.value).toBe('p1')
  expect(room.isHost.value).toBe(true)
  expect(storage.get('utamowa-room:ABCDE')).toBe('secret')

  first.drop()
  expect(room.status.value).toBe('reconnecting')
  vi.advanceTimersByTime(1000)
  const second = FakeSocket.all[1]!
  second.open()
  expect(second.sent[0]).toEqual({ type: 'join', code: 'ABCDE', name: '나', token: 'secret' })

  room.leave()
  expect(room.room.value).toBeNull()
  expect(room.status.value).toBe('idle')
})

test('a failed join shows the error and stops reconnecting', () => {
  storage.set('utamowa-room:ZZZZZ', 'old-token')
  const room = useQuizRoom(() => 'ws://test')
  room.join('zzzzz', '나')
  const socket = FakeSocket.all[0]!
  socket.open()
  expect(socket.sent[0]).toEqual({ type: 'join', code: 'ZZZZZ', name: '나', token: 'old-token' })
  socket.receive({ type: 'error', code: 'room_not_found', message: '방을 찾을 수 없어요.' })
  expect(room.error.value).toBe('방을 찾을 수 없어요.')
  expect(room.status.value).toBe('closed')
  expect(FakeSocket.all).toHaveLength(1)
})

test('chat lines arrive live, survive snapshots and reset with a new game', () => {
  const room = useQuizRoom(() => 'ws://test')
  room.create('나')
  const socket = FakeSocket.all[0]!
  socket.open()
  socket.receive({
    type: 'welcome',
    you: { id: 'p1', token: 't' },
    room: { ...snapshot, chat: [line(1)] },
  })
  socket.receive({ type: 'chat', message: line(2) })
  socket.receive({ type: 'chat', message: line(2) }) // duplicate ignored
  expect(room.chat.value.map((m) => m.id)).toEqual([1, 2])
  room.send({ type: 'chat', text: '정답일까' })
  expect(socket.sent.at(-1)).toEqual({ type: 'chat', text: '정답일까' })
  socket.receive({
    type: 'room',
    room: { ...snapshot, chat: [line(1), line(2), line(3, '나님 정답!')] },
  })
  expect(room.chat.value.map((m) => m.id)).toEqual([1, 2, 3])
  socket.receive({ type: 'room', room: { ...snapshot, chat: [] } }) // a new game clears the chat
  expect(room.chat.value).toEqual([])
  socket.receive({ type: 'error', code: 'too_early', message: '노래가 시작된 뒤에 맞혀 주세요.' })
  expect(room.errorCode.value).toBe('too_early')
  expect(room.status.value).toBe('open') // a chat error does not drop the room
})

test('mergeChat keeps older local lines only when they continue the snapshot', () => {
  expect(mergeChat([line(1), line(2)], [line(3), line(4)]).map((m) => m.id)).toEqual([1, 2, 3, 4])
  expect(mergeChat([line(1)], [line(5)]).map((m) => m.id)).toEqual([5])
  expect(mergeChat([line(1)], [])).toEqual([])
})
