// Quizzes: taste-type result and "who sang it" rounds. Read-only; nothing is stored on the server.
import { isMock } from './config'
import { ApiError, request } from './http'

export interface QuizArtist {
  id: number
  name: string
  name_ko: string | null
  avatar_url: string | null
  agency: string | null
}
export interface QuizClip {
  archive_id: number
  video_id: string
  start_seconds: number
  artist_id: number
  artist_name: string | null
  artist_name_ko: string | null
}
export interface AxisScores {
  energy: number
  mood: number
  origin: number
  sound: number
}
export interface TasteSong {
  song_id: number
  title: string
  title_ko: string | null
  original_artist: string | null
  type: string
  matched_axes: number
  performance_count: number
  singer_count: number
  clip: QuizClip | null
}
export interface TasteArtistMatch extends QuizArtist {
  similarity: number
  profile: AxisScores
  labeled_performances: number
  song: TasteSong | null
}
export interface TasteResult {
  type_code: string
  scores: AxisScores
  artists: TasteArtistMatch[]
  songs: TasteSong[]
  analyzed_artists: number
  analyzed_songs: number
}
export type SingerDifficulty = 'easy' | 'normal' | 'hard'
export interface SingerQuestion {
  performance_id: number
  archive_id: number
  video_id: string
  start_seconds: number
  end_seconds: number | null
  broadcast_at: string | null
  song: { id: number; title: string; title_ko: string | null; original_artist: string | null }
  choices: QuizArtist[]
  answer_id: number
}
export interface SingerRound {
  difficulty: SingerDifficulty
  questions: SingerQuestion[]
}
export interface SingerPool {
  artist_count: number
  min_performances: number
  agencies: { name: string; artist_count: number }[]
}

const mockError = () => new ApiError(503, '목업 모드에서는 퀴즈 데이터를 불러오지 않아요.')

export function tasteResult(scores: AxisScores, signal?: AbortSignal) {
  if (isMock) return Promise.reject(mockError())
  const params = new URLSearchParams(
    Object.entries(scores).map(([key, value]) => [key, value.toFixed(3)]),
  )
  return request<TasteResult>(`/api/quiz/taste/result?${params}`, signal)
}

export function singerPool(signal?: AbortSignal) {
  if (isMock) return Promise.reject(mockError())
  return request<SingerPool>('/api/quiz/singer/pool', signal)
}

export async function singerRound(
  options: { difficulty: SingerDifficulty; agencies: string[]; count?: number },
  signal?: AbortSignal,
) {
  if (isMock) throw mockError()
  const params = new URLSearchParams({
    difficulty: options.difficulty,
    count: String(options.count ?? 10),
  })
  for (const agency of options.agencies) params.append('agency', agency)
  try {
    return await request<SingerRound>(`/api/quiz/singer/round?${params}`, signal)
  } catch (error) {
    if (error instanceof ApiError && error.status === 422)
      throw new ApiError(422, '고른 범위에 VTuber가 4명 이상 있어야 문제를 낼 수 있어요.')
    throw error
  }
}

/** Embed URL for a short listening window; the browser plays only that part. */
export function clipEmbedUrl(videoId: string, start: number, seconds?: number) {
  const params = new URLSearchParams({
    autoplay: '1',
    playsinline: '1',
    rel: '0',
    start: String(Math.max(0, Math.floor(start))),
    origin: window.location.origin,
  })
  if (seconds) params.set('end', String(Math.floor(start + seconds)))
  return `https://www.youtube.com/embed/${videoId}?${params}`
}
