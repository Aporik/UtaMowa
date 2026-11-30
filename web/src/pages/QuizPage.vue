<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Headphones, Sparkles } from '@lucide/vue'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import TasteQuiz from '@/components/TasteQuiz.vue'
import SingerQuiz from '@/components/SingerQuiz.vue'

const route = useRoute()
const router = useRouter()
const view = computed(() => (route.query.view === 'singer' ? 'singer' : 'taste'))
function changeView(value: string | number) {
  router.replace({ query: { ...route.query, view: value === 'singer' ? 'singer' : undefined } })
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
      </TabsList>
      <TabsContent value="taste"><TasteQuiz /></TabsContent>
      <TabsContent value="singer"><SingerQuiz /></TabsContent>
    </Tabs>
  </div>
</template>
