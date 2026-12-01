<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Headphones, Sparkles, Users } from '@lucide/vue'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import TasteQuiz from '@/components/TasteQuiz.vue'
import SingerQuiz from '@/components/SingerQuiz.vue'

const route = useRoute()
const router = useRouter()
// 같이 맞추기 is a local-only beta (2026-12-01): the tab exists only on the Vite dev server.
const roomsEnabled = import.meta.env.DEV
// Loaded only in dev, so production builds leave the room code out.
const QuizRoom = roomsEnabled
  ? defineAsyncComponent(() => import('@/components/QuizRoom.vue'))
  : null
const VIEWS = (roomsEnabled ? ['singer', 'room'] : ['singer']) as readonly string[]
const view = computed(
  () =>
    VIEWS.find((value) => value === route.query.view) ??
    (roomsEnabled && route.query.room ? 'room' : 'taste'),
)
function changeView(value: string | number) {
  const next = VIEWS.find((item) => item === value)
  router.replace({ query: { ...route.query, view: next } })
}
</script>

<template>
  <div class="page-container page-enter quiz-page">
    <div class="page-heading">
      <h1>퀴즈</h1>
    </div>
    <Tabs :model-value="view" @update:model-value="changeView">
      <TabsList variant="line" class="mb-6">
        <TabsTrigger value="taste">
          <Sparkles />
          취향 유형 테스트
        </TabsTrigger>
        <TabsTrigger value="singer">
          <Headphones />
          누가 불렀게?
        </TabsTrigger>
        <TabsTrigger v-if="roomsEnabled" value="room">
          <Users />
          같이 맞추기
          <span class="room-beta">베타</span>
        </TabsTrigger>
      </TabsList>
      <TabsContent value="taste"><TasteQuiz /></TabsContent>
      <TabsContent value="singer"><SingerQuiz /></TabsContent>
      <TabsContent v-if="QuizRoom" value="room"><component :is="QuizRoom" /></TabsContent>
    </Tabs>
  </div>
</template>
