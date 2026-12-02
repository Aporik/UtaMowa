<script setup lang="ts">
import { ListOrdered, Play, Shuffle, Square, Star, StarOff } from '@lucide/vue'
import type { PlaylistMode } from '@/composables/usePlaylist'

// Play-all / play-starred buttons, order/shuffle switch and bulk star actions for a song list.
// The parent owns the playlist; `starred` counts starred songs in the list as currently shown.
defineProps<{ active: boolean; disabled?: boolean; starred: number; total: number }>()
const mode = defineModel<PlaylistMode>('mode', { required: true })
const emit = defineEmits<{
  play: []
  playStarred: []
  stop: []
  starAll: []
  clearStars: []
}>()
</script>

<template>
  <div class="playlist-controls">
    <button
      v-if="active"
      type="button"
      class="playlist-play active"
      aria-label="연속 재생 멈추기"
      title="연속 재생 멈추기"
      @click="emit('stop')"
    >
      <Square aria-hidden="true" />
    </button>
    <template v-else>
      <button
        type="button"
        class="playlist-play"
        :disabled="disabled"
        aria-label="목록 연속 재생"
        title="목록 연속 재생"
        @click="emit('play')"
      >
        <Play aria-hidden="true" />
      </button>
      <button
        type="button"
        class="playlist-starred"
        :disabled="!starred"
        :aria-label="`별표만 재생 (${starred}곡)`"
        :title="starred ? `별표만 재생 (${starred}곡)` : '별표한 곡이 없어요'"
        @click="emit('playStarred')"
      >
        <Star aria-hidden="true" />
        <span>{{ starred }}</span>
      </button>
    </template>
    <div class="view-mode-toggle" role="group" aria-label="연속 재생 순서">
      <button
        type="button"
        :aria-pressed="mode === 'order'"
        aria-label="위에서부터 순서대로"
        title="위에서부터 순서대로"
        @click="mode = 'order'"
      >
        <ListOrdered aria-hidden="true" />
      </button>
      <button
        type="button"
        :aria-pressed="mode === 'shuffle'"
        aria-label="무작위"
        title="무작위"
        @click="mode = 'shuffle'"
      >
        <Shuffle aria-hidden="true" />
      </button>
    </div>
    <div class="view-mode-toggle" role="group" aria-label="목록 별표">
      <button
        type="button"
        :disabled="!total || starred === total"
        aria-label="지금 목록 전체 별표"
        title="지금 목록 전체 별표"
        @click="emit('starAll')"
      >
        <Star aria-hidden="true" />
      </button>
      <button
        type="button"
        :disabled="!starred"
        aria-label="지금 목록 별표 지우기"
        title="지금 목록 별표 지우기"
        @click="emit('clearStars')"
      >
        <StarOff aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
