<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { RouterLink } from 'vue-router'
import { ArrowLeft } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import SingerQuiz from '@/components/SingerQuiz.vue'
import TasteQuiz from '@/components/TasteQuiz.vue'

const props = defineProps<{
  game: 'singer' | 'taste' | 'room'
}>()

// The room screen is loaded only when a room is opened.
const QuizRoom = defineAsyncComponent(() => import('@/components/QuizRoom.vue'))

const title = computed(() => {
  if (props.game === 'singer') return '누가 불렀게?'
  if (props.game === 'room') return '같이 맞추기'
  return '취향 유형 테스트'
})
</script>

<template>
  <div class="page-container page-enter quiz-page">
    <Button as-child variant="ghost" class="back-link">
      <RouterLink to="/games">
        <ArrowLeft data-icon="inline-start" />
        게임 목록
      </RouterLink>
    </Button>
    <div class="page-heading">
      <h1>{{ title }}</h1>
    </div>
    <SingerQuiz v-if="game === 'singer'" />
    <TasteQuiz v-else-if="game === 'taste'" />
    <QuizRoom v-else-if="game === 'room'" />
  </div>
</template>
