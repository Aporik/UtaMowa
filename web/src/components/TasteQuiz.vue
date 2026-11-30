<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowLeft, ArrowUpRight, Guitar, Play, RotateCcw, Sparkles } from '@lucide/vue'
import {
  tasteResult,
  type QuizClip,
  type TasteArtistMatch,
  type TasteResult,
  type TasteSong,
} from '@/api/quiz'
import { displayName } from '@/lib/display-name'
import {
  AXES,
  AXIS_LABELS,
  QUESTIONS,
  scoreAnswers,
  scoreHikigatari,
  typeCode,
  TYPES,
} from '@/lib/taste-quiz'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import ResourceState from '@/components/ResourceState.vue'
import QuizClipDialog, { type QuizClipTarget } from '@/components/QuizClipDialog.vue'

const STORAGE_KEY = 'utamowa-taste-quiz'
interface Saved {
  started: boolean
  answers: (number | null)[]
}
function load(): Saved {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') as Saved | null
    if (saved && Array.isArray(saved.answers) && saved.answers.length === QUESTIONS.length)
      return saved
  } catch {
    /* storage unavailable: start fresh */
  }
  return { started: false, answers: QUESTIONS.map(() => null) }
}
const state = ref<Saved>(load())
watch(
  state,
  (value) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(value))
    } catch {
      /* progress just is not remembered */
    }
  },
  { deep: true },
)
const index = computed(() => state.value.answers.findIndex((answer) => answer == null))
const finished = computed(() => state.value.started && index.value === -1)
const question = computed(() => (index.value >= 0 ? QUESTIONS[index.value] : null))
const scores = computed(() => scoreAnswers(state.value.answers))
const hikigatari = computed(() => scoreHikigatari(state.value.answers))
const hikigatariLabel = computed(() =>
  hikigatari.value >= 0.75
    ? '히키가타리를 정말 좋아해요'
    : hikigatari.value > 0
      ? '히키가타리도 좋아해요'
      : hikigatari.value < 0
        ? '반주 음원 노래를 더 좋아해요'
        : '',
)
const code = computed(() => typeCode(scores.value))
const type = computed(() => TYPES[code.value])

function answer(option: number) {
  if (index.value < 0) return
  state.value.answers[index.value] = option
}
function back() {
  const last = index.value === -1 ? QUESTIONS.length - 1 : index.value - 1
  if (last >= 0) state.value.answers[last] = null
  else state.value.started = false
}
function restart() {
  state.value = { started: true, answers: QUESTIONS.map(() => null) }
}

const result = ref<TasteResult | null>(null)
const loading = ref(false)
const error = ref('')
let controller: AbortController | undefined
async function fetchResult() {
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  error.value = ''
  result.value = null
  try {
    result.value = await tasteResult(scores.value, hikigatari.value, controller.signal)
  } catch (e) {
    if (!controller.signal.aborted)
      error.value = e instanceof Error ? e.message : '결과를 불러오지 못했어요.'
  } finally {
    loading.value = false
  }
}
watch(finished, (done) => done && fetchResult(), { immediate: true })

const clip = ref<QuizClipTarget | null>(null)
function play(song: TasteSong, source: QuizClip) {
  clip.value = {
    title: song.title_ko || song.title,
    subtitle: [
      displayName(source.artist_name ?? '', source.artist_name_ko),
      source.hikigatari ? '弾き語り' : '',
      `원곡 ${song.original_artist ?? '미상'}`,
    ]
      .filter(Boolean)
      .join(' · '),
    archiveId: source.archive_id,
    videoId: source.video_id,
    start: source.start_seconds,
  }
}
// Up to three songs; an older cached response may only carry `song`.
function artistSongs(artist: TasteArtistMatch) {
  return artist.songs?.length ? artist.songs : artist.song ? [artist.song] : []
}
function percent(value: number) {
  return `${Math.round(value * 100)}%`
}
// Position on a two-pole bar: 0% = first pole, 100% = second pole.
function barPosition(value: number) {
  return `${((value + 1) / 2) * 100}%`
}
function letterClass(songCode: string, position: number) {
  return songCode[position] === code.value[position]
    ? 'match'
    : songCode[position] === '-'
      ? 'unknown'
      : ''
}
</script>

<template>
  <section v-if="!state.started" class="quiz-intro" aria-label="취향 유형 테스트 소개">
    <p class="quiz-lead">
      {{ QUESTIONS.length }}문항에 답하면 4가지 축으로 노래 취향 유형을 알려 드려요. 결과에는 그
      취향의 곡을 실제로 자주 부르는 VTuber와 대표곡이 나와요.
    </p>
    <ul class="quiz-axes">
      <li v-for="axis in AXES" :key="axis">
        <strong>{{ AXIS_LABELS[axis].name }}</strong>
        {{ AXIS_LABELS[axis].poles[0] }} ({{ AXIS_LABELS[axis].letters[0] }}) ↔
        {{ AXIS_LABELS[axis].poles[1] }} ({{ AXIS_LABELS[axis].letters[1] }})
      </li>
      <li>
        <strong>보너스</strong>
        히키가타리 취향은 닮은 VTuber를 고를 때 반영해요
      </li>
    </ul>
    <Button size="lg" @click="restart">
      <Sparkles data-icon="inline-start" />
      테스트 시작하기
    </Button>
  </section>

  <section v-else-if="question" class="quiz-play" aria-label="취향 유형 질문">
    <div class="quiz-status">
      <p class="quiz-label">Q{{ index + 1 }} / {{ QUESTIONS.length }}</p>
      <Button variant="ghost" size="sm" @click="back">
        <ArrowLeft data-icon="inline-start" />
        이전
      </Button>
    </div>
    <div
      class="worldcup-progress"
      role="progressbar"
      :aria-valuenow="index"
      :aria-valuemin="0"
      :aria-valuemax="QUESTIONS.length"
      :aria-label="`전체 ${QUESTIONS.length}문항 중 ${index}문항 완료`"
    >
      <span :style="{ width: `${(index / QUESTIONS.length) * 100}%` }" />
    </div>
    <h2 :key="index" class="quiz-question">{{ question.prompt }}</h2>
    <div :key="`options-${index}`" class="quiz-options">
      <button
        v-for="(option, optionIndex) in question.options"
        :key="option.label"
        type="button"
        class="quiz-option"
        @click="answer(optionIndex)"
      >
        <span class="quiz-option-number" aria-hidden="true">{{ optionIndex + 1 }}</span>
        {{ option.label }}
      </button>
    </div>
  </section>

  <section v-else class="quiz-result" aria-label="취향 유형 결과">
    <article class="quiz-type-card">
      <p class="quiz-label">나의 노래 취향 유형</p>
      <h2 class="quiz-type-code">{{ code }}</h2>
      <p class="quiz-type-name">{{ type?.name }}</p>
      <p class="quiz-type-description">{{ type?.description }}</p>
      <p class="quiz-axis-caption">네 글자의 뜻</p>
      <dl class="quiz-axis-bars">
        <div v-for="axis in AXES" :key="axis" class="quiz-axis-bar">
          <dt>{{ AXIS_LABELS[axis].name }}</dt>
          <dd>
            <span class="quiz-axis-pole" :class="{ active: scores[axis] < 0 }">
              <Badge
                as="span"
                :variant="scores[axis] < 0 ? 'default' : 'outline'"
                class="quiz-axis-letter"
              >
                {{ AXIS_LABELS[axis].letters[0] }}
              </Badge>
              {{ AXIS_LABELS[axis].poles[0] }}
              <span v-if="scores[axis] < 0" class="sr-only">내 유형</span>
            </span>
            <span class="quiz-axis-track" aria-hidden="true">
              <span class="quiz-axis-dot" :style="{ left: barPosition(scores[axis]) }" />
            </span>
            <span class="quiz-axis-pole" :class="{ active: scores[axis] >= 0 }">
              <Badge
                as="span"
                :variant="scores[axis] >= 0 ? 'default' : 'outline'"
                class="quiz-axis-letter"
              >
                {{ AXIS_LABELS[axis].letters[1] }}
              </Badge>
              {{ AXIS_LABELS[axis].poles[1] }}
              <span v-if="scores[axis] >= 0" class="sr-only">내 유형</span>
            </span>
          </dd>
        </div>
      </dl>
      <p v-if="hikigatariLabel" class="quiz-hikigatari">
        <Guitar aria-hidden="true" />
        {{ hikigatariLabel }}
      </p>
      <details class="quiz-method">
        <summary>결과는 어떻게 나오나요?</summary>
        <ul>
          <li>
            <strong>내 유형</strong>
            · 이 테스트를 위해 만든 문항의 답변마다 미리 정한 점수를 더해요. 각 축에서 더 가까운
            쪽의 글자를 고르고, 점수가 정확히 가운데면 오른쪽 글자를 써요.
          </li>
          <li>
            <strong>VTuber와 대표곡</strong>
            · 우타와꾸 방송의 세트리스트에서 누가 어떤 곡을 얼마나 불렀는지 집계해요. 추천 화면과
            같은 곡 태그로 가창 경향을 비교해 VTuber를 고르고, 유형 대표곡은 내 네 글자 중 세 글자
            이상이 일치하는 곡에서 골라요. 곡 태그는 AI로 추정해 붙였고 아직 검수 전이에요.
          </li>
          <li>
            <strong>히키가타리</strong>
            · 방송 제목에 弾き語り 표기가 있는 비율을 VTuber 추천에 반영해요. ‘제일 좋아요’를 고르면
            사운드 점수도 생악기 쪽으로 기울어요.
          </li>
        </ul>
        <p v-if="result">
          이번 결과는 태그된 곡 {{ result.analyzed_songs.toLocaleString('ko-KR') }}곡과 VTuber
          {{ result.analyzed_artists.toLocaleString('ko-KR') }}명의 가창 경향을 바탕으로 했어요.
        </p>
      </details>
    </article>

    <ResourceState
      :loading="loading"
      :error="error"
      :empty="!loading && !error && !result?.artists.length"
      title="비교할 가창 기록이 아직 없어요"
      @retry="fetchResult"
    >
      <template v-if="result">
        <h3 class="quiz-section-title">이 취향과 닮은 VTuber</h3>
        <div class="quiz-matches">
          <article v-for="(artist, rank) in result.artists" :key="artist.id" class="quiz-match">
            <div class="quiz-match-head">
              <Avatar class="quiz-avatar">
                <AvatarImage v-if="artist.avatar_url" :src="artist.avatar_url" alt="" />
                <AvatarFallback>{{ artist.name.slice(0, 1) }}</AvatarFallback>
              </Avatar>
              <div class="min-w-0">
                <p class="quiz-match-rank">
                  {{ rank + 1 }}위 · 일치도 {{ percent(artist.similarity) }}
                </p>
                <RouterLink :to="`/artists/${artist.id}`" class="quiz-match-name">
                  {{ displayName(artist.name, artist.name_ko) }}
                </RouterLink>
                <p v-if="artist.agency" class="quiz-muted">{{ artist.agency }}</p>
              </div>
            </div>
            <div class="quiz-feature-tags">
              <Badge
                v-if="artist.hikigatari"
                :title="`곡을 찾은 가창의 ${percent(artist.hikigatari_share)}가 弾き語り 방송이에요`"
              >
                <Guitar data-icon="inline-start" />
                히키가타리
              </Badge>
              <Badge v-for="tag in artist.feature_tags" :key="tag" variant="secondary">
                {{ tag }}
              </Badge>
              <span v-if="!artist.feature_tags.length && !artist.hikigatari" class="quiz-muted">
                여러 장르를 고르게 불러요
              </span>
            </div>
            <div v-if="artistSongs(artist).length" class="quiz-match-songs">
              <p class="quiz-muted">대표곡</p>
              <ol>
                <li v-for="song in artistSongs(artist)" :key="song.song_id" class="quiz-match-song">
                  <div class="min-w-0">
                    <p class="quiz-song-title">{{ song.title_ko || song.title }}</p>
                    <p class="quiz-muted">{{ song.original_artist }}</p>
                  </div>
                  <Button
                    v-if="song.clip"
                    size="icon"
                    variant="outline"
                    :aria-label="`${displayName(artist.name, artist.name_ko)}의 ${song.title} 듣기`"
                    @click="play(song, song.clip)"
                  >
                    <Play />
                  </Button>
                </li>
              </ol>
            </div>
          </article>
        </div>

        <h3 class="quiz-section-title">{{ code }} 유형의 대표곡</h3>
        <ol class="quiz-songs">
          <li v-for="song in result.songs" :key="song.song_id" class="quiz-song">
            <div class="min-w-0">
              <p class="quiz-song-title">{{ song.title_ko || song.title }}</p>
              <p class="quiz-muted">
                {{ song.original_artist }} · VTuber {{ song.singer_count }}명이
                {{ song.performance_count.toLocaleString('ko-KR') }}번 불렀어요
              </p>
            </div>
            <span class="quiz-song-code" :aria-label="`곡 유형 ${song.type}`">
              <span
                v-for="(letter, position) in song.type"
                :key="position"
                :class="letterClass(song.type, position)"
              >
                {{ letter }}
              </span>
            </span>
            <Button
              v-if="song.clip"
              size="icon"
              variant="outline"
              :aria-label="`${song.title} 듣기`"
              @click="play(song, song.clip)"
            >
              <Play />
            </Button>
          </li>
        </ol>
        <Button as-child variant="outline" class="mb-6">
          <RouterLink to="/recommend">
            추천 화면에서 태그로 더 찾아보기
            <ArrowUpRight data-icon="inline-end" />
          </RouterLink>
        </Button>
      </template>
    </ResourceState>

    <div class="quiz-result-actions">
      <Button size="lg" @click="restart">
        <RotateCcw data-icon="inline-start" />
        다시 테스트하기
      </Button>
      <Badge variant="secondary">진행 상황과 결과는 이 브라우저에만 저장돼요</Badge>
    </div>
  </section>
  <QuizClipDialog :clip="clip" @close="clip = null" />
</template>
