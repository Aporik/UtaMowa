<script setup lang="ts">
import { LayoutGrid, List } from '@lucide/vue'
import {
  chooseListView,
  listView,
  type ListView,
  type ListViewSection,
} from '@/composables/preferences'

// Card/list switch for one song or video list. The choice is remembered per section in this browser.
defineProps<{ section: ListViewSection; label?: string }>()
const options: { value: ListView; text: string; icon: typeof List }[] = [
  { value: 'card', text: '카드형', icon: LayoutGrid },
  { value: 'list', text: '리스트형', icon: List },
]
</script>

<template>
  <div class="view-mode-toggle" role="group" :aria-label="label ?? '보기 방식'">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :aria-pressed="listView(section) === option.value"
      :aria-label="option.text"
      :title="option.text"
      @click="chooseListView(section, option.value)"
    >
      <component :is="option.icon" aria-hidden="true" />
    </button>
  </div>
</template>
