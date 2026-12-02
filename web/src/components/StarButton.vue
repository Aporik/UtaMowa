<script setup lang="ts">
import { Star } from '@lucide/vue'
import { isStarred, toggleStar } from '@/composables/preferences'

// Star toggle for one song video; stars are kept in this browser for "별표만 재생".
const props = defineProps<{ videoId: string; title: string }>()
function toggle(event: MouseEvent) {
  // Inside a clickable card: star only, never open the song.
  event.preventDefault()
  event.stopPropagation()
  toggleStar(props.videoId)
}
</script>

<template>
  <button
    type="button"
    class="star-button"
    :aria-pressed="isStarred(videoId)"
    :aria-label="`${title} ${isStarred(videoId) ? '별표 해제' : '별표'}`"
    :title="isStarred(videoId) ? '별표 해제' : '별표'"
    @click="toggle"
  >
    <Star aria-hidden="true" />
  </button>
</template>
