// WebSocket connection to a title-quiz room: join/create, reconnect with the room token, clock offset.
import { computed, getCurrentInstance, onBeforeUnmount, ref, shallowRef } from 'vue'
import {
  roomSocketUrl,
  type RoomClientMessage,
  type RoomServerMessage,
  type RoomSnapshot,
} from '@/api/quiz-room'

const TOKEN_PREFIX = 'utamowa-room:'
const PING_MS = 20000
const RETRY_MS = [1000, 2000, 4000, 8000, 8000]

function savedToken(code: string) {
  try {
    return sessionStorage.getItem(TOKEN_PREFIX + code)
  } catch {
    return null
  }
}
function saveToken(code: string, token: string) {
  try {
    sessionStorage.setItem(TOKEN_PREFIX + code, token)
  } catch {
    /* reconnect after a reload just joins as a new player */
  }
}

export type RoomConnection = 'idle' | 'connecting' | 'open' | 'reconnecting' | 'closed'

export function useQuizRoom(socketUrl: () => string = () => roomSocketUrl()) {
  const room = shallowRef<RoomSnapshot | null>(null)
  const me = ref<string | null>(null)
  const status = ref<RoomConnection>('idle')
  const error = ref('')
  /** server clock minus local clock, in milliseconds */
  const offset = ref(0)
  let socket: WebSocket | null = null
  let pingTimer: ReturnType<typeof setInterval> | undefined
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let retries = 0
  let pingSentAt = 0
  let bestRoundTrip = Number.POSITIVE_INFINITY
  let first: RoomClientMessage | null = null
  let name = ''
  let leaving = false

  const isHost = computed(() => !!room.value && room.value.host === me.value)
  const serverNow = () => Date.now() + offset.value

  function send(message: RoomClientMessage) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message))
  }
  function ping() {
    pingSentAt = Date.now()
    send({ type: 'ping' })
  }
  function onMessage(event: MessageEvent) {
    let message: RoomServerMessage
    try {
      message = JSON.parse(String(event.data)) as RoomServerMessage
    } catch {
      return
    }
    if (message.type === 'pong') {
      const received = Date.now()
      const roundTrip = received - pingSentAt
      // Keep the estimate from the quickest exchange; it has the smallest error.
      if (roundTrip >= 0 && roundTrip <= bestRoundTrip) {
        bestRoundTrip = roundTrip
        offset.value = message.server_now - (pingSentAt + roundTrip / 2)
      }
      return
    }
    if (message.type === 'error') {
      error.value = message.message
      if (message.code === 'replaced') stop()
      // A failed join/create leaves no room to reconnect to.
      if (!room.value) stop()
      return
    }
    if (message.type === 'welcome') {
      me.value = message.you.id
      saveToken(message.room.code, message.you.token)
      first = { type: 'join', code: message.room.code, name, token: message.you.token }
      retries = 0
      error.value = ''
    }
    if (bestRoundTrip === Number.POSITIVE_INFINITY)
      offset.value = message.room.server_now - Date.now()
    room.value = message.room
  }
  function open() {
    clearTimeout(retryTimer)
    status.value = retries ? 'reconnecting' : 'connecting'
    const ws = new WebSocket(socketUrl())
    socket = ws
    ws.onopen = () => {
      status.value = 'open'
      if (first) send(first)
      ping()
      clearInterval(pingTimer)
      pingTimer = setInterval(ping, PING_MS)
    }
    ws.onmessage = onMessage
    ws.onclose = () => {
      if (socket !== ws) return
      clearInterval(pingTimer)
      socket = null
      if (leaving || !room.value || retries >= RETRY_MS.length) {
        status.value = 'closed'
        if (!leaving && room.value) error.value = '연결이 끊겼어요. 다시 입장해 주세요.'
        return
      }
      status.value = 'reconnecting'
      retryTimer = setTimeout(open, RETRY_MS[retries++])
    }
  }
  function connect(message: RoomClientMessage & { type: 'create' | 'join' }) {
    stop()
    leaving = false
    error.value = ''
    name = message.name
    first =
      message.type === 'join'
        ? {
            ...message,
            code: message.code.toUpperCase(),
            token: savedToken(message.code.toUpperCase()),
          }
        : message
    retries = 0
    bestRoundTrip = Number.POSITIVE_INFINITY
    open()
  }
  function stop() {
    leaving = true
    clearInterval(pingTimer)
    clearTimeout(retryTimer)
    const ws = socket
    socket = null
    ws?.close()
    status.value = 'closed'
  }
  function leave() {
    stop()
    room.value = null
    me.value = null
    first = null
    status.value = 'idle'
  }
  if (getCurrentInstance()) onBeforeUnmount(stop)

  return {
    room,
    me,
    status,
    error,
    offset,
    isHost,
    serverNow,
    create: (playerName: string) => connect({ type: 'create', name: playerName }),
    join: (code: string, playerName: string) => connect({ type: 'join', code, name: playerName }),
    leave,
    send,
  }
}
