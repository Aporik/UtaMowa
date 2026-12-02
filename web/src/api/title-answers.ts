import { ApiError, request } from './http'

/** Title quiz (같이 맞추기) answers of one recording. Unedited values come from the unreviewed answer file. */
export type TitleAnswers = {
  recording_id: number
  title: string
  version: number | null
  edited: boolean
  clean_title: string | null
  ko_translation: string | null
  ko_reading: string | null
  ko_hanja: string | null
  aliases: string[]
}
export type TitleAnswersDraft = Omit<TitleAnswers, 'recording_id' | 'title' | 'edited'>

const answersPath = (id: number) => `/api/recordings/${id}/title-answers`

export const loadTitleAnswers = (id: number, signal?: AbortSignal) =>
  request<TitleAnswers>(answersPath(id), signal)

export async function saveTitleAnswers(id: number, draft: TitleAnswersDraft, editorKey: string) {
  let response: Response
  try {
    response = await fetch(answersPath(id), {
      method: 'PUT',
      redirect: 'error',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'X-Lyrics-Editor-Key': editorKey,
      },
      body: JSON.stringify(draft),
      signal: AbortSignal.timeout(30000),
    })
  } catch {
    throw new ApiError(0, '저장 결과를 확인하지 못했어요. 같은 내용으로 다시 시도할 수 있어요.')
  }
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: 'API 연결 설정을 확인해 주세요.',
      403: '편집 키가 올바르지 않아요.',
      404: '녹음을 찾지 못했어요.',
      409: '다른 곳에서 먼저 수정됐어요. 최신 내용을 불러온 뒤 다시 수정해 주세요.',
      422: '입력 형식을 확인해 주세요. 각 칸은 300자, 별칭은 20개까지예요.',
      503: '편집 설정이나 서버 연결을 확인해 주세요.',
    }
    throw new ApiError(response.status, messages[response.status] ?? '정답을 저장하지 못했어요.')
  }
  return (await response.json()) as TitleAnswers
}
