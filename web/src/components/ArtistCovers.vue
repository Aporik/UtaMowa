<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, watch, onScopeDispose } from 'vue'
import { ChevronDown } from '@lucide/vue'
import { api } from '@/api/client'
import type { Cover, CoverOrder, ExploredSong } from '@/api/types'
import { useResource } from '@/composables/useResource'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import ResourceState from '@/components/ResourceState.vue'
import CoverCard from '@/components/CoverCard.vue'
import SongVideoDialog from '@/components/SongVideoDialog.vue'
import ViewModeToggle from '@/components/ViewModeToggle.vue'
import PlaylistControls from '@/components/PlaylistControls.vue'
import { usePlaylist } from '@/composables/usePlaylist'
import StarButton from '@/components/StarButton.vue'
import { isStarred, setStars } from '@/composables/preferences'
import { listView } from '@/composables/preferences'
const props = defineProps<{ artistId: number; artistName?: string }>()
// Covers play in the same in-page dialog as original songs.
const playing = shallowRef<ExploredSong | null>(null)
let trigger: HTMLElement | null = null
function asSong(cover: Cover): ExploredSong {
  return {
    key: `cover:${cover.id}`,
    title: cover.title,
    title_ko: null,
    artist_name: props.artistName ?? '',
    youtube_video_id: cover.youtube_video_id,
    view_count: cover.view_count ?? null,
    views_updated_at: null,
    performance_count: null,
    artist_count: null,
    archive_id: null,
    start_seconds: null,
    published_at: cover.published_at,
  }
}
function play(cover: Cover, from: HTMLElement) {
  trigger = from
  playing.value = asSong(cover)
}
function close() {
  playing.value = null
  playlist.stop()
  nextTick(() => {
    if (trigger?.isConnected) trigger.focus()
  })
}
const order = ref<CoverOrder>('latest')
const extra = ref<Cover[]>([])
const moreLoading = ref(false)
const moreError = ref('')
let controller: AbortController | undefined
const { data, loading, error, reload } = useResource(
  (signal) => api.coverPage(props.artistId, 0, 12, signal, order.value),
  [() => props.artistId, order],
)
watch(data, () => {
  controller?.abort()
  extra.value = []
  moreLoading.value = false
  moreError.value = ''
  playlist.stop()
})
onScopeDispose(() => controller?.abort())
const covers = computed(() => [...(data.value?.items ?? []), ...extra.value])
// Continuous playback over the covers as currently sorted, in the same dialog.
const playable = (cover: Cover) => /^[A-Za-z0-9_-]{11}$/.test(cover.youtube_video_id)
const playlist = usePlaylist(
  () => covers.value.filter(playable),
  (cover) => `cover:${cover.id}`,
)
const playableIds = computed(() => covers.value.filter(playable).map((c) => c.youtube_video_id))
const starredCount = computed(() => playableIds.value.filter(isStarred).length)
const starredOnly = (cover: Cover) => isStarred(cover.youtube_video_id)
function startPlaylist(filter: ((cover: Cover) => boolean) | null = null) {
  const first = playlist.start(filter)
  if (first) playing.value = asSong(first)
}
async function playNext() {
  const current = playing.value?.key ?? null
  let next = playlist.next(current)
  if (
    !next &&
    playlist.active.value &&
    playlist.mode.value === 'order' &&
    (data.value?.total ?? 0) > covers.value.length
  ) {
    await loadMore()
    next = playlist.next(current)
  }
  if (next) playing.value = asSong(next)
  else playlist.stop()
}
async function loadMore() {
  if (moreLoading.value) return
  const current = data.value
  const artist = props.artistId
  const request = new AbortController()
  controller = request
  moreLoading.value = true
  moreError.value = ''
  try {
    const page = await api.coverPage(artist, covers.value.length, 12, request.signal, order.value)
    if (!request.signal.aborted && data.value === current && props.artistId === artist)
      extra.value.push(...page.items)
  } catch (e) {
    if (!request.signal.aborted)
      moreError.value = e instanceof Error ? e.message : '커버 영상을 불러오지 못했어요.'
  } finally {
    if (controller === request) moreLoading.value = false
  }
}
</script>
<template>
  <section aria-label="커버 영상">
    <div class="section-heading">
      <h2 class="live-archive-title">
        커버 영상
        <span v-if="data">{{ data.total }}개</span>
      </h2>
      <div class="section-heading-tools">
        <PlaylistControls
          v-model:mode="playlist.mode.value"
          :active="playlist.active.value"
          :disabled="!covers.some(playable)"
          :starred="starredCount"
          :total="playableIds.length"
          @play="startPlaylist()"
          @play-starred="startPlaylist(starredOnly)"
          @stop="playlist.stop"
          @star-all="setStars(playableIds, true)"
          @clear-stars="setStars(playableIds, false)"
        />
        <ViewModeToggle section="artist-covers" label="커버 영상 보기 방식" />
        <Select v-model="order">
          <SelectTrigger class="w-40" aria-label="커버 영상 정렬"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectGroup>
              <SelectItem value="latest">최신순</SelectItem>
              <SelectItem value="oldest">오래된순</SelectItem>
              <SelectItem value="views">조회수 높은순</SelectItem>
            </SelectGroup>
          </SelectContent>
        </Select>
      </div>
    </div>
    <ResourceState
      :loading="loading"
      :error="error"
      :empty="!covers.length"
      title="등록된 커버 영상이 없습니다"
      @retry="reload"
    >
      <div class="live-grid" :class="{ 'as-list': listView('artist-covers') === 'list' }">
        <div v-for="cover in covers" :key="cover.id" class="starrable-card">
          <CoverCard :cover="cover" @play="play" />
          <StarButton
            v-if="playable(cover)"
            class="star-on-card"
            :video-id="cover.youtube_video_id"
            :title="cover.title"
          />
        </div>
      </div>
      <Button
        v-if="(data?.total ?? 0) > covers.length"
        variant="outline"
        class="mx-auto mt-8 flex"
        :disabled="moreLoading"
        @click="loadMore"
      >
        더보기
        <ChevronDown data-icon="inline-end" />
      </Button>
      <p v-if="moreError" role="alert" class="text-sm text-destructive mt-3">{{ moreError }}</p>
    </ResourceState>
    <SongVideoDialog :song="playing" @close="close" @ended="playNext" />
  </section>
</template>
