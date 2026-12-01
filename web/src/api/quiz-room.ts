// Multiplayer original-song title quiz rooms (beta). Rooms live in the API process only.
import { isMock } from './config'
import { request } from './http'

export const ROOM_COUNTS = [5, 10, 15, 20] as const
export const ROOM_LISTEN_SECONDS = [15, 20, 30] as const
export const ROOM_AGENCIES = ['KAMITSUBAKI', 'RK Music', 'RIOT MUSIC', 'Re:AcT'] as const
export const ROOM_MAX_PLAYERS = 8
export const ROOM_NAME_MAX = 12

export interface RoomPool {
  total: number
  min_songs: number
  agencies: { name: string; count: number }[]
}
export interface RoomSettings {
  count: number
  listen_seconds: number
  agencies: string[]
}
export interface RoomPlayer {
  id: string
  name: string
  score: number
  connected: boolean
  answered: boolean
}
export interface RoomOption {
  title: string
  title_ko: string | null
  artist: string
}
export interface RoomQuestion {
  index: number
  video_id: string
  clip_start: number
  listen_seconds: number
  /** Server epoch milliseconds when everyone starts playing */
  play_at: number
  options: RoomOption[]
  my_choice: number | null
}
export interface RoomReveal {
  correct: number
  song: { title: string; title_ko: string | null; artist: string; video_id: string }
  results: { player: string; choice: number; correct: boolean; points: number; seconds: number }[]
}
export interface RoomRank {
  player: string
  name: string
  score: number
  correct: number
}
export type RoomState = 'lobby' | 'loading' | 'question' | 'reveal' | 'finished'
export interface RoomSnapshot {
  code: string
  state: RoomState
  host: string
  settings: RoomSettings
  index: number
  total: number
  server_now: number
  players: RoomPlayer[]
  question?: RoomQuestion
  reveal?: RoomReveal
  ranking?: RoomRank[]
}
export type RoomServerMessage =
  | { type: 'welcome'; you: { id: string; token: string }; room: RoomSnapshot }
  | { type: 'room'; room: RoomSnapshot }
  | { type: 'pong'; server_now: number }
  | { type: 'error'; code: string; message: string }
export type RoomClientMessage =
  | { type: 'create'; name: string }
  | { type: 'join'; code: string; name: string; token?: string | null }
  | { type: 'settings'; settings: Partial<RoomSettings> }
  | { type: 'start' }
  | { type: 'answer'; index: number; choice: number }
  | { type: 'next' }
  | { type: 'ping' }

export function roomPool(signal?: AbortSignal): Promise<RoomPool> {
  if (isMock)
    return Promise.resolve({
      total: 0,
      min_songs: 4,
      agencies: ROOM_AGENCIES.map((name) => ({ name, count: 0 })),
    })
  return request<RoomPool>('/api/quiz/rooms/pool', signal)
}

export function roomSocketUrl(location: Pick<Location, 'protocol' | 'host'> = window.location) {
  return `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/quiz/rooms/ws`
}

export function roomInviteUrl(code: string, location: Pick<Location, 'origin'> = window.location) {
  return `${location.origin}/quiz?view=room&room=${encodeURIComponent(code)}`
}

/** Points for a correct answer: 500 plus up to 500 for speed (same rule as the server). */
export const ROOM_BASE_POINTS = 500
