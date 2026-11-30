<script setup lang="ts">
// Plays one setlist moment (archive video from the song's start time) or a cover video in a dialog.
import { computed } from 'vue'
import { ArrowUpRight } from '@lucide/vue'
import { clipEmbedUrl } from '@/api/quiz'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'

export interface QuizClipTarget {
  title: string
  subtitle: string
  /** Setlist archive for the "이 방송 세트리스트" link; null for a cover video */
  archiveId: number | null
  videoId: string
  start: number
}
const props = defineProps<{ clip: QuizClipTarget | null }>()
const emit = defineEmits<{ close: [] }>()
const src = computed(() => (props.clip ? clipEmbedUrl(props.clip.videoId, props.clip.start) : ''))
</script>
<template>
  <Dialog
    :open="Boolean(clip)"
    @update:open="
      (open) => {
        if (!open) emit('close')
      }
    "
  >
    <DialogContent class="gap-0 overflow-hidden p-0 sm:max-w-[min(94vw,960px)]">
      <DialogHeader class="p-6 pr-16">
        <DialogTitle>{{ clip?.title }}</DialogTitle>
        <DialogDescription>{{ clip?.subtitle }}</DialogDescription>
      </DialogHeader>
      <div v-if="clip" class="quiz-clip-player">
        <iframe
          :key="src"
          :src="src"
          :title="`${clip.title} YouTube 재생`"
          allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
          allowfullscreen
          referrerpolicy="strict-origin-when-cross-origin"
        />
      </div>
      <div v-if="clip?.archiveId" class="flex justify-end p-4">
        <Button as-child variant="outline" size="sm">
          <RouterLink :to="`/lives/${clip.archiveId}`" @click="emit('close')">
            이 방송 세트리스트
            <ArrowUpRight data-icon="inline-end" />
          </RouterLink>
        </Button>
      </div>
    </DialogContent>
  </Dialog>
</template>
