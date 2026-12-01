<script setup lang="ts">
// "같이 맞추기" (beta): friends join a room by code or invite link, hear the same original-song MV
// clip at the same time and pick its title; faster correct answers score more. Nothing is saved.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowRight,
  Check,
  Copy,
  Crown,
  DoorOpen,
  Headphones,
  LogOut,
  Play,
  RotateCcw,
  Users,
  WifiOff,
  X,
} from '@lucide/vue'
import {
  ROOM_AGENCIES,
  ROOM_COUNTS,
  ROOM_LISTEN_SECONDS,
  ROOM_MAX_PLAYERS,
  ROOM_NAME_MAX,
  roomInviteUrl,
  roomPool,
  type RoomSettings,
} from '@/api/quiz-room'
import { isMock } from '@/api/config'
import { useResource } from '@/composables/useResource'
import { useQuizRoom } from '@/composables/useQuizRoom'
import { displayName } from '@/lib/display-name'
import RoomClipPlayer from '@/components/RoomClipPlayer.vue'
import { Button } from '@/components/ui/button'
import { Field, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'

const NAME_KEY = 'utamowa-room-name'
const route = useRoute()
const router = useRouter()
const { room, me, status, error, isHost, serverNow, create, join, leave, send } = useQuizRoom()
const { data: pool, error: poolError } = useResource((signal) => roomPool(signal), [])

function loadName() {
  try {
    return localStorage.getItem(NAME_KEY) ?? ''
  } catch {
    return ''
  }
}
const name = ref(loadName())
const code = ref(typeof route.query.room === 'string' ? route.query.room.toUpperCase() : '')
const invited = computed(() => typeof route.query.room === 'string' && !!route.query.room)
const trimmedName = computed(() => name.value.trim().slice(0, ROOM_NAME_MAX))
function remember() {
  try {
    localStorage.setItem(NAME_KEY, trimmedName.value)
  } catch {
    /* name is just not remembered */
  }
}
function createRoom() {
  if (!trimmedName.value) return
  remember()
  create(trimmedName.value)
}
function joinRoom() {
  if (!trimmedName.value || !code.value.trim()) return
  remember()
  join(code.value.trim(), trimmedName.value)
}
// Keep the room code in the address so a reload or a shared link comes back to the same room.
watch(
  () => room.value?.code,
  (value) => {
    if (value && route.query.room !== value)
      router.replace({ query: { ...route.query, view: 'room', room: value } })
  },
)
function exit() {
  leave()
  code.value = ''
  router.replace({ query: { ...route.query, room: undefined } })
}

// Lobby
const copied = ref(false)
async function copyInvite() {
  if (!room.value) return
  try {
    await navigator.clipboard.writeText(roomInviteUrl(room.value.code))
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    copied.value = false
  }
}
function changeSettings(patch: Partial<RoomSettings>) {
  send({ type: 'settings', settings: patch })
}
function toggleAgency(agency: string) {
  const current = room.value?.settings.agencies ?? []
  changeSettings({
    agencies: current.includes(agency) ? current.filter((a) => a !== agency) : [...current, agency],
  })
}
const scopeCount = computed(() => {
  const picked = room.value?.settings.agencies ?? []
  if (!pool.value) return null
  if (!picked.length) return pool.value.total
  return pool.value.agencies
    .filter((a) => picked.includes(a.name))
    .reduce((sum, a) => sum + a.count, 0)
})
const hostName = computed(
  () => room.value?.players.find((p) => p.id === room.value?.host)?.name ?? '',
)

// Question
const question = computed(() => room.value?.question ?? null)
const reveal = computed(() => room.value?.reveal ?? null)
const myChoice = computed(() => question.value?.my_choice ?? null)
const now = ref(serverNow())
const clock = setInterval(() => (now.value = serverNow()), 200)
onBeforeUnmount(() => clearInterval(clock))
const countdown = computed(() => {
  const q = question.value
  if (!q) return null
  const untilStart = q.play_at - now.value
  if (untilStart > 0) return { phase: 'ready' as const, seconds: Math.ceil(untilStart / 1000) }
  const left = q.play_at + q.listen_seconds * 1000 - now.value
  return { phase: 'listen' as const, seconds: Math.max(0, Math.ceil(left / 1000)) }
})
function answer(choice: number) {
  if (!question.value || myChoice.value != null || room.value?.state !== 'question') return
  send({ type: 'answer', index: question.value.index, choice })
}
function optionState(index: number) {
  if (reveal.value) {
    if (index === reveal.value.correct) return 'correct'
    if (index === myChoice.value) return 'wrong'
    return 'dim'
  }
  return index === myChoice.value ? 'picked' : ''
}
function pickedBy(index: number) {
  if (!reveal.value || !room.value) return []
  return reveal.value.results
    .filter((r) => r.choice === index)
    .map((r) => room.value?.players.find((p) => p.id === r.player)?.name ?? '')
}
const myResult = computed(() => reveal.value?.results.find((r) => r.player === me.value) ?? null)
const scoreboard = computed(() =>
  [...(room.value?.players ?? [])].sort((a, b) => b.score - a.score),
)
function pointsOf(playerId: string) {
  return reveal.value?.results.find((r) => r.player === playerId)?.points ?? null
}
function optionTitle(title: string, titleKo: string | null) {
  return displayName(title, titleKo)
}
</script>

<template>
  <section v-if="isMock" class="quiz-intro">
    <p class="quiz-muted">목업 모드에서는 같이 맞추기를 사용할 수 없어요.</p>
  </section>

  <!-- Entry -->
  <section v-else-if="!room" class="quiz-intro room-entry" aria-label="같이 맞추기 입장">
    <p class="quiz-lead">
      친구들과 같은 방에 들어가 오리지널 곡 MV를 같은 시간에 듣고, 누가 먼저 제목을 맞히는지 겨뤄요.
      빨리 맞힐수록 점수가 높아요.
      <span class="room-beta">베타</span>
    </p>
    <FieldGroup>
      <Field>
        <FieldLabel for="room-name">닉네임</FieldLabel>
        <Input
          id="room-name"
          v-model="name"
          :maxlength="ROOM_NAME_MAX"
          autocomplete="nickname"
          placeholder="방에서 보일 이름"
          @keydown.enter="invited ? joinRoom() : createRoom()"
        />
      </Field>
      <Field>
        <FieldLabel for="room-code">방 코드</FieldLabel>
        <div class="room-join-row">
          <Input
            id="room-code"
            v-model="code"
            maxlength="5"
            autocapitalize="characters"
            placeholder="초대받은 방 코드 5자리"
            class="room-code-input"
            @keydown.enter="joinRoom"
          />
          <Button
            :variant="invited ? 'default' : 'outline'"
            :disabled="!trimmedName || code.trim().length < 5 || status === 'connecting'"
            @click="joinRoom"
          >
            <DoorOpen data-icon="inline-start" />
            입장
          </Button>
        </div>
      </Field>
    </FieldGroup>
    <div v-if="!invited" class="worldcup-start">
      <Button size="lg" :disabled="!trimmedName || status === 'connecting'" @click="createRoom">
        <Users data-icon="inline-start" />
        {{ status === 'connecting' ? '연결 중…' : '방 만들기' }}
      </Button>
    </div>
    <p v-if="error" class="worldcup-pool" role="alert">{{ error }}</p>
    <p class="worldcup-hint">
      방을 만들면 초대 링크를 복사해 친구에게 보낼 수 있어요. 최대 {{ ROOM_MAX_PLAYERS }}명까지
      들어올 수 있고, 기록은 저장하지 않아요. 휴대폰은 소리가 자동으로 나오지 않으면 '소리 켜고
      재생'을 눌러 주세요.
    </p>
  </section>

  <section v-else class="room" aria-label="같이 맞추기 방">
    <div class="quiz-status">
      <p class="quiz-label">
        방 코드
        <strong class="room-code">{{ room.code }}</strong>
        <template v-if="room.state === 'question' || room.state === 'reveal'">
          · Q{{ room.index + 1 }} / {{ room.total }}
        </template>
      </p>
      <div class="room-status-actions">
        <span v-if="status === 'reconnecting'" class="room-offline" role="status">
          <WifiOff aria-hidden="true" />
          다시 연결 중…
        </span>
        <Button variant="ghost" size="sm" @click="exit">
          <LogOut data-icon="inline-start" />
          나가기
        </Button>
      </div>
    </div>
    <p v-if="error" class="worldcup-pool" role="alert">{{ error }}</p>

    <!-- Lobby -->
    <template v-if="room.state === 'lobby' || room.state === 'loading'">
      <div class="room-invite">
        <Button variant="outline" @click="copyInvite">
          <component :is="copied ? Check : Copy" data-icon="inline-start" />
          {{ copied ? '복사했어요' : '초대 링크 복사' }}
        </Button>
        <span class="quiz-muted">또는 방 코드 {{ room.code }}를 알려 주세요</span>
      </div>

      <h2 class="room-heading">참가자 {{ room.players.length }} / {{ ROOM_MAX_PLAYERS }}</h2>
      <ul class="room-players">
        <li v-for="player in room.players" :key="player.id" :class="{ me: player.id === me }">
          <Crown v-if="player.id === room.host" class="room-crown" aria-label="방장" />
          <span>{{ player.name }}</span>
          <span v-if="player.id === me" class="quiz-muted">(나)</span>
          <WifiOff v-if="!player.connected" class="room-offline-icon" aria-label="연결 끊김" />
        </li>
      </ul>

      <FieldGroup class="room-settings">
        <Field>
          <FieldLabel>문제 수</FieldLabel>
          <ToggleGroup
            type="single"
            variant="outline"
            :model-value="String(room.settings.count)"
            :disabled="!isHost"
            aria-label="문제 수"
            @update:model-value="(v) => v && changeSettings({ count: Number(v) })"
          >
            <ToggleGroupItem v-for="n in ROOM_COUNTS" :key="n" :value="String(n)">
              {{ n }}문제
            </ToggleGroupItem>
          </ToggleGroup>
        </Field>
        <Field>
          <FieldLabel>듣는 시간</FieldLabel>
          <ToggleGroup
            type="single"
            variant="outline"
            :model-value="String(room.settings.listen_seconds)"
            :disabled="!isHost"
            aria-label="듣는 시간"
            @update:model-value="(v) => v && changeSettings({ listen_seconds: Number(v) })"
          >
            <ToggleGroupItem v-for="n in ROOM_LISTEN_SECONDS" :key="n" :value="String(n)">
              {{ n }}초
            </ToggleGroupItem>
          </ToggleGroup>
        </Field>
        <Field>
          <FieldLabel id="room-agency">출제 범위</FieldLabel>
          <div class="quiz-agency-chips" role="group" aria-labelledby="room-agency">
            <button
              type="button"
              class="quiz-agency-chip"
              :aria-pressed="room.settings.agencies.length === 0"
              :disabled="!isHost"
              @click="changeSettings({ agencies: [] })"
            >
              <Check
                v-if="room.settings.agencies.length === 0"
                class="quiz-agency-check"
                aria-hidden="true"
              />
              전체
              <span v-if="pool" class="quiz-agency-count">{{ pool.total }}곡</span>
            </button>
            <button
              v-for="agency in ROOM_AGENCIES"
              :key="agency"
              type="button"
              class="quiz-agency-chip"
              :aria-pressed="room.settings.agencies.includes(agency)"
              :disabled="!isHost"
              @click="toggleAgency(agency)"
            >
              <Check
                v-if="room.settings.agencies.includes(agency)"
                class="quiz-agency-check"
                aria-hidden="true"
              />
              {{ agency }}
              <span v-if="pool" class="quiz-agency-count">
                {{ pool.agencies.find((a) => a.name === agency)?.count ?? 0 }}곡
              </span>
            </button>
          </div>
          <p class="worldcup-hint">
            <template v-if="poolError">{{ poolError }}</template>
            <template v-else>
              공식 채널 MV가 있는 오리지널 곡
              <template v-if="scopeCount != null">{{ scopeCount }}곡</template>
              중에서 나와요. 보기는 가능하면 같은 가수의 다른 곡으로 채워요.
            </template>
          </p>
        </Field>
      </FieldGroup>

      <div class="worldcup-start">
        <Button
          v-if="isHost"
          size="lg"
          :disabled="room.state === 'loading' || status !== 'open'"
          @click="send({ type: 'start' })"
        >
          <Play data-icon="inline-start" />
          {{ room.state === 'loading' ? '문제 준비 중…' : `${room.settings.count}문제 시작하기` }}
        </Button>
        <p v-else class="quiz-muted">방장 {{ hostName }}님이 시작하기를 기다리고 있어요.</p>
      </div>
    </template>

    <!-- Question / reveal -->
    <template v-else-if="question && (room.state === 'question' || room.state === 'reveal')">
      <div
        class="worldcup-progress"
        role="progressbar"
        :aria-valuenow="room.index"
        :aria-valuemin="0"
        :aria-valuemax="room.total"
        :aria-label="`전체 ${room.total}문제 중 ${room.index}문제 완료`"
      >
        <span :style="{ width: `${((room.index + (reveal ? 1 : 0)) / room.total) * 100}%` }" />
      </div>

      <h2 class="quiz-question">
        <template v-if="reveal">
          「{{ optionTitle(reveal.song.title, reveal.song.title_ko) }}」
          <span>{{ reveal.song.artist }}</span>
        </template>
        <template v-else>
          이 곡의 제목은?
          <span v-if="countdown?.phase === 'ready'">{{ countdown.seconds }}초 뒤 시작해요</span>
          <span v-else>남은 시간 {{ countdown?.seconds }}초</span>
        </template>
      </h2>

      <div class="quiz-listen">
        <RoomClipPlayer
          :video-id="question.video_id"
          :clip-start="question.clip_start"
          :play-at="question.play_at"
          :listen-seconds="question.listen_seconds"
          :server-now="serverNow"
          :hidden="!reveal"
        />
      </div>

      <div class="quiz-choices room-choices">
        <button
          v-for="(option, index) in question.options"
          :key="index"
          type="button"
          class="quiz-choice"
          :class="optionState(index)"
          :disabled="myChoice != null || !!reveal || countdown?.phase === 'ready'"
          @click="answer(index)"
        >
          <span class="min-w-0">
            <span class="quiz-choice-name">{{ optionTitle(option.title, option.title_ko) }}</span>
            <span class="quiz-muted">{{ option.artist }}</span>
            <span v-if="reveal && pickedBy(index).length" class="room-picked">
              {{ pickedBy(index).join(', ') }}
            </span>
          </span>
          <Check v-if="optionState(index) === 'correct'" class="quiz-choice-mark" />
          <X v-else-if="optionState(index) === 'wrong'" class="quiz-choice-mark" />
        </button>
      </div>

      <div v-if="reveal" class="quiz-feedback" role="status">
        <p :class="myResult?.correct ? 'quiz-correct' : 'quiz-wrong'">
          <template v-if="myResult?.correct">
            정답! +{{ myResult.points }}점 ({{ myResult.seconds }}초)
          </template>
          <template v-else-if="myResult">아쉬워요. 0점</template>
          <template v-else>시간이 끝났어요. 0점</template>
        </p>
        <Button v-if="isHost" size="lg" @click="send({ type: 'next' })">
          {{ room.index + 1 < room.total ? '다음 문제' : '결과 보기' }}
          <ArrowRight data-icon="inline-end" />
        </Button>
        <p v-else class="quiz-muted">방장이 넘기거나 잠시 후 자동으로 넘어가요.</p>
      </div>
      <p v-else-if="myChoice != null" class="quiz-muted" role="status">
        답을 냈어요. 다른 사람을 기다리는 중…
      </p>

      <ol class="room-scoreboard" aria-label="점수">
        <li v-for="player in scoreboard" :key="player.id" :class="{ me: player.id === me }">
          <span class="room-score-name">
            <Crown v-if="player.id === room.host" class="room-crown" aria-label="방장" />
            {{ player.name }}
            <WifiOff v-if="!player.connected" class="room-offline-icon" aria-label="연결 끊김" />
          </span>
          <span v-if="!reveal" class="quiz-muted">
            {{ player.answered ? '답함' : '고르는 중' }}
          </span>
          <span v-else-if="pointsOf(player.id)" class="quiz-correct">
            +{{ pointsOf(player.id) }}
          </span>
          <strong>{{ player.score }}점</strong>
        </li>
      </ol>
    </template>

    <!-- Finished -->
    <template v-else-if="room.state === 'finished' && room.ranking">
      <article class="quiz-type-card">
        <p class="quiz-label">{{ room.total }}문제 결과</p>
        <h2 class="quiz-type-code">{{ room.ranking[0]?.name }} 우승!</h2>
        <p class="quiz-type-description">
          {{ room.ranking[0]?.score }}점 · {{ room.ranking[0]?.correct }}문제 정답
        </p>
      </article>
      <ol class="room-scoreboard room-ranking">
        <li
          v-for="(rank, i) in room.ranking"
          :key="rank.player"
          :class="{ me: rank.player === me }"
        >
          <span class="room-score-name">{{ i + 1 }}. {{ rank.name }}</span>
          <span class="quiz-muted">{{ rank.correct }} / {{ room.total }} 정답</span>
          <strong>{{ rank.score }}점</strong>
        </li>
      </ol>
      <div class="quiz-result-actions">
        <Button v-if="isHost" size="lg" @click="send({ type: 'start' })">
          <RotateCcw data-icon="inline-start" />
          같은 설정으로 다시
        </Button>
        <p v-else class="quiz-muted">방장이 다시 시작할 수 있어요.</p>
        <Button size="lg" variant="outline" @click="exit">
          <LogOut data-icon="inline-start" />
          나가기
        </Button>
      </div>
    </template>
    <p v-else class="quiz-muted">
      <Headphones class="inline size-4" />
      준비 중…
    </p>
  </section>
</template>
