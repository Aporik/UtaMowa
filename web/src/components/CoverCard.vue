<script setup lang="ts">
import { computed, ref } from 'vue'
import { Play, Music2 } from '@lucide/vue'
import type { Cover } from '@/api/types'
import { formatDate, formatTime } from '@/lib/dates'
import { Badge } from '@/components/ui/badge'
import { formatSubscribers } from '@/lib/subscribers'
const props = defineProps<{ cover: Cover }>()
const emit = defineEmits<{ play: [cover: Cover, trigger: HTMLElement] }>()
const failed = ref(false)
const validId = computed(() => /^[A-Za-z0-9_-]{11}$/.test(props.cover.youtube_video_id))
const url = computed(() =>
  validId.value ? `https://www.youtube.com/watch?v=${props.cover.youtube_video_id}` : undefined,
)
// A plain click plays in the page; modified/middle clicks keep opening YouTube in a new tab.
function click(event: MouseEvent) {
  if (
    !url.value ||
    event.button !== 0 ||
    event.ctrlKey ||
    event.metaKey ||
    event.shiftKey ||
    event.altKey
  )
    return
  event.preventDefault()
  emit('play', props.cover, event.currentTarget as HTMLElement)
}
</script>
<template>
  <component
    :is="url ? 'a' : 'article'"
    :href="url"
    :target="url ? '_blank' : undefined"
    rel="noopener noreferrer"
    class="live-card"
    :aria-haspopup="url ? 'dialog' : undefined"
    :aria-label="url ? `${cover.title} 재생` : undefined"
    @click="click"
  >
    <div class="live-thumb">
      <img
        v-if="validId && !failed"
        :src="`https://i.ytimg.com/vi/${cover.youtube_video_id}/hqdefault.jpg`"
        :alt="cover.title"
        loading="lazy"
        width="480"
        height="360"
        @error="failed = true"
      />
      <Music2 v-else class="size-12" />
      <span v-if="url" class="live-play" aria-hidden="true">
        <Play fill="currentColor" class="size-5" />
      </span>
      <Badge
        v-if="cover.duration_seconds && cover.duration_seconds > 0"
        variant="secondary"
        class="absolute bottom-3 right-3"
      >
        {{ formatTime(cover.duration_seconds) }}
      </Badge>
    </div>
    <h3>{{ cover.title }}</h3>
    <div class="live-meta">
      <p>{{ formatDate(cover.published_at ?? '', { month: '2-digit', day: '2-digit' }) }}</p>
      <template v-if="cover.view_count != null">
        <span aria-hidden="true">・</span>
        <span :title="`조회수 ${cover.view_count.toLocaleString('ko-KR')}회`">
          조회수 {{ formatSubscribers(cover.view_count) }}회
        </span>
      </template>
    </div>
  </component>
</template>
