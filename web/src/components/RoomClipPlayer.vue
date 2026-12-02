<script setup lang="ts">
// Plays the room's clip so everyone in the room hears the same part at the same time.
// - One YouTube player for the whole room; each question only swaps the video, so a sound
//   permission granted once (autoplay or the "소리 켜고 재생" tap) carries over.
// - During the lead time before `playAt` the clip is loaded muted and held at `clipStart`, so the
//   start does not wait for buffering.
// - While the clip is being listened to, each browser compares its position with where the clip
//   should be by the server clock and seeks when it is off by more than DRIFT_SECONDS (late
//   joiners, buffering stalls). A stopped or muted player is restarted, then offers the button.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Headphones, Volume2 } from '@lucide/vue'
import { loadYouTube, type YouTubePlayer } from '@/lib/youtube'
import { Button } from '@/components/ui/button'

const props = defineProps<{
  videoId: string
  clipStart: number
  playAt: number
  listenSeconds: number
  serverNow: () => number
  /** Cover the video while players are answering */
  hidden: boolean
  /** Seconds until the clip starts (5..1), shown large on the cover */
  countdown?: number | null
}>()

const SYNC_MS = 500
const DRIFT_SECONDS = 0.6
const SEEK_COOLDOWN_MS = 1500
/** Checks in a row a player may stay stopped or muted before asking for a tap */
const STUCK_CHECKS = 3
// YouTube player states
const ENDED = 0
const PLAYING = 1
const BUFFERING = 3

const host = ref<HTMLElement>()
const blocked = ref(false)
const failed = ref('')
let player: YouTubePlayer | undefined
let ready = false
let loadedId = ''
let started = false
let lastSeek = 0
let stuck = 0
let mutedChecks = 0
let sync: ReturnType<typeof setInterval> | undefined
let startTimer: ReturnType<typeof setTimeout> | undefined
let destroyed = false

/** Where the clip should be now by the server clock */
function expected() {
  return props.clipStart + Math.max(0, (props.serverNow() - props.playAt) / 1000)
}
function listening() {
  const now = props.serverNow()
  return now >= props.playAt && now < props.playAt + props.listenSeconds * 1000
}
function call(action: (p: YouTubePlayer) => void) {
  try {
    if (player && ready) action(player)
  } catch {
    /* player detached */
  }
}

/** Load the clip muted and hold it at the start until everyone begins together. */
function prime() {
  started = false
  stuck = 0
  mutedChecks = 0
  blocked.value = false
  failed.value = ''
  clearTimeout(startTimer)
  call((p) => {
    p.mute()
    if (loadedId !== props.videoId) {
      loadedId = props.videoId
      p.loadVideoById({ videoId: props.videoId, startSeconds: props.clipStart })
    } else {
      p.seekTo(props.clipStart, true)
      p.playVideo()
    }
  })
  scheduleStart()
}
function scheduleStart() {
  clearTimeout(startTimer)
  const wait = props.playAt - props.serverNow()
  // Re-check after the timer: the clock offset can move a few milliseconds meanwhile.
  if (wait > 0) startTimer = setTimeout(scheduleStart, Math.min(wait, 1000))
  else if (listening()) start()
}
function start() {
  started = true
  lastSeek = Date.now()
  call((p) => {
    p.unMute()
    p.seekTo(expected(), true)
    p.playVideo()
  })
}
function onStateChange(state: number) {
  // Primed clip started playing before the shared start: hold it at the start, muted.
  if (state === PLAYING && !started && props.serverNow() < props.playAt)
    call((p) => {
      p.pauseVideo()
      p.seekTo(props.clipStart, true)
    })
}
function tick() {
  if (!player || !ready || blocked.value || failed.value) return
  if (!listening()) return
  if (!started) return start()
  call((p) => {
    const state = p.getPlayerState()
    if (state === PLAYING) {
      stuck = 0
      if (p.isMuted()) {
        p.unMute()
        mutedChecks++
        if (mutedChecks >= STUCK_CHECKS) blocked.value = true
      } else mutedChecks = 0
      const drift = p.getCurrentTime() - expected()
      if (Math.abs(drift) > DRIFT_SECONDS && Date.now() - lastSeek > SEEK_COOLDOWN_MS) {
        lastSeek = Date.now()
        p.seekTo(expected(), true)
      }
    } else if (state !== BUFFERING && state !== ENDED) {
      // Unstarted, paused or cued while it should be playing: try again, then ask for a tap.
      stuck++
      if (stuck >= STUCK_CHECKS) blocked.value = true
      else start()
    }
  })
}

async function create() {
  try {
    const yt = await loadYouTube()
    if (destroyed || !host.value) return
    const target = document.createElement('div')
    host.value.replaceChildren(target)
    loadedId = props.videoId
    player = new yt.Player(target, {
      videoId: props.videoId,
      width: '100%',
      height: '100%',
      playerVars: {
        autoplay: 0,
        start: Math.floor(props.clipStart),
        playsinline: 1,
        rel: 0,
        disablekb: 1,
        origin: window.location.origin,
      },
      events: {
        onReady() {
          if (destroyed) return
          ready = true
          loadedId = ''
          prime()
        },
        onStateChange(event) {
          onStateChange(event.data)
        },
        onAutoplayBlocked() {
          blocked.value = true
        },
        onError() {
          failed.value = '이 영상은 여기서 재생할 수 없어요.'
        },
      },
    })
  } catch (e) {
    if (!destroyed) failed.value = e instanceof Error ? e.message : '재생하지 못했어요.'
  }
}
function resume() {
  blocked.value = false
  stuck = 0
  mutedChecks = 0
  if (listening()) start()
  else call((p) => p.unMute())
}

onMounted(() => {
  void create()
  sync = setInterval(tick, SYNC_MS)
})
watch(
  () => [props.videoId, props.playAt, props.clipStart],
  () => {
    if (ready) prime()
  },
)
onBeforeUnmount(() => {
  destroyed = true
  clearInterval(sync)
  clearTimeout(startTimer)
  try {
    player?.destroy()
  } catch {
    /* already gone */
  }
  player = undefined
})
</script>

<template>
  <div class="quiz-listen-media">
    <div ref="host" class="stream-player-host" />
    <div v-if="hidden && countdown" class="quiz-listen-cover room-countdown" aria-live="polite">
      <span :key="countdown" class="room-countdown-number">{{ countdown }}</span>
      <p>곧 시작해요</p>
    </div>
    <div v-else-if="hidden" class="quiz-listen-cover playing">
      <Headphones class="size-10" aria-hidden="true" />
      <p>{{ listenSeconds }}초 동안 듣고 맞혀 보세요</p>
      <span class="quiz-wave" aria-hidden="true">
        <i />
        <i />
        <i />
        <i />
        <i />
      </span>
    </div>
    <div v-if="blocked || failed" class="room-player-alert">
      <p>{{ failed || '브라우저가 소리 재생을 막았어요.' }}</p>
      <Button v-if="!failed" size="sm" @click="resume">
        <Volume2 data-icon="inline-start" />
        소리 켜고 재생
      </Button>
    </div>
  </div>
</template>
