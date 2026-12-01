<script setup lang="ts">
// Plays the room's clip from the shared start time. Each browser seeks to where the clip should be
// "now" by the server clock, so late loaders join in sync (1~2 s apart across devices is expected).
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
}>()

const host = ref<HTMLElement>()
const blocked = ref(false)
const failed = ref('')
let player: YouTubePlayer | undefined
let ready = false
let generation = 0
let startTimer: ReturnType<typeof setTimeout> | undefined

function position() {
  return props.clipStart + Math.max(0, (props.serverNow() - props.playAt) / 1000)
}
function play() {
  if (!player || !ready) return
  if (props.serverNow() < props.playAt) return
  try {
    player.unMute()
    player.seekTo(position(), true)
    player.playVideo()
  } catch {
    /* player detached */
  }
}
function dispose() {
  generation++
  ready = false
  clearTimeout(startTimer)
  try {
    player?.destroy()
  } catch {
    /* already gone */
  }
  player = undefined
}
async function setup() {
  dispose()
  blocked.value = false
  failed.value = ''
  const current = generation
  try {
    const yt = await loadYouTube()
    if (current !== generation || !host.value) return
    const target = document.createElement('div')
    host.value.replaceChildren(target)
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
          if (current !== generation) return
          ready = true
          const wait = props.playAt - props.serverNow()
          if (wait > 0) startTimer = setTimeout(play, wait)
          else play()
        },
        onAutoplayBlocked() {
          if (current === generation) blocked.value = true
        },
        onError() {
          if (current === generation) failed.value = '이 영상은 여기서 재생할 수 없어요.'
        },
      },
    })
  } catch (e) {
    if (current === generation) failed.value = e instanceof Error ? e.message : '재생하지 못했어요.'
  }
}
function resume() {
  blocked.value = false
  play()
}
onMounted(setup)
watch(() => [props.videoId, props.playAt], setup)
onBeforeUnmount(dispose)
</script>

<template>
  <div class="quiz-listen-media">
    <div ref="host" class="stream-player-host" />
    <div v-if="hidden" class="quiz-listen-cover playing">
      <Headphones class="size-10" aria-hidden="true" />
      <p>{{ listenSeconds }}초 동안 듣고 제목을 맞혀 보세요</p>
      <span class="quiz-wave" aria-hidden="true">
        <i />
        <i />
        <i />
        <i />
        <i />
      </span>
    </div>
    <div v-if="blocked || failed" class="room-player-alert">
      <p>{{ failed || '브라우저가 자동 재생을 막았어요.' }}</p>
      <Button v-if="!failed" size="sm" @click="resume">
        <Volume2 data-icon="inline-start" />
        소리 켜고 재생
      </Button>
    </div>
  </div>
</template>
