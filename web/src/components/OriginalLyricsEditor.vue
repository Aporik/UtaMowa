<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ApiError } from '@/api/http'
import {
  loadLyricsForEdit,
  saveLyrics,
  type LyricsEditDraft,
  type SavedLyrics,
} from '@/api/lyrics-editor'
import { loadTitleAnswers, saveTitleAnswers, type TitleAnswers } from '@/api/title-answers'
import type { ExploredSong } from '@/api/types'
import { useResource } from '@/composables/useResource'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldDescription, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import ResourceState from './ResourceState.vue'

const props = defineProps<{ song: ExploredSong | null }>()
const emit = defineEmits<{ close: []; saved: [song: ExploredSong, lyrics: SavedLyrics] }>()
const readExisting = ref(false)
const editing = computed(() => Boolean(props.song?.lyrics_recording_id) || readExisting.value)
const recordingId = computed(() => props.song?.lyrics_recording_id ?? props.song?.recording_id)
const empty: Omit<LyricsEditDraft, 'lyrics_source_url'> & { lyrics_source_url: string } = {
  version: null,
  original_lyrics: '',
  translation_ko: '',
  pronunciation_ko: '',
  lyrics_source_url: '',
}
const draft = reactive({ ...empty })
const key = ref('')
const saving = ref(false)
const errorMessage = ref('')
const conflicting = ref(false)
const rejectedKey = ref(false)
// Title translation and reading (the 같이 맞추기 answers), saved separately after the lyrics.
const title = reactive({ ko_translation: '', ko_reading: '' })
const titleAnswers = ref<TitleAnswers | null>(null)
const titleError = ref('')
const { data: loadedTitle } = useResource(
  (signal) =>
    recordingId.value
      ? loadTitleAnswers(recordingId.value, signal).catch(() => null)
      : Promise.resolve(null),
  [() => props.song],
)
watch(loadedTitle, (value) => {
  titleAnswers.value = value
  title.ko_translation = value?.ko_translation ?? ''
  title.ko_reading = value?.ko_reading ?? ''
})
const titleChanged = computed(
  () =>
    !!titleAnswers.value &&
    (title.ko_translation.trim() !== (titleAnswers.value.ko_translation ?? '') ||
      title.ko_reading.trim() !== (titleAnswers.value.ko_reading ?? '')),
)
const { data, error, loading, reload } = useResource(
  (signal) =>
    editing.value && recordingId.value
      ? loadLyricsForEdit(recordingId.value, signal)
      : Promise.resolve(null),
  [() => props.song, readExisting],
)

watch(
  () => props.song,
  () => {
    readExisting.value = false
    Object.assign(draft, empty)
    key.value = ''
    errorMessage.value = ''
    titleError.value = ''
    conflicting.value = false
    rejectedKey.value = false
  },
)
watch(data, (value) => {
  if (!value) return
  const { version, original_lyrics, translation_ko, pronunciation_ko, lyrics_source_url } = value
  Object.assign(draft, {
    version,
    original_lyrics,
    translation_ko,
    pronunciation_ko,
    lyrics_source_url: lyrics_source_url ?? '',
  })
})

function refreshLyrics() {
  conflicting.value = false
  errorMessage.value = ''
  if (editing.value) reload()
  else readExisting.value = true
}

async function submit() {
  const song = props.song
  const id = recordingId.value
  if (
    !song ||
    !id ||
    saving.value ||
    conflicting.value ||
    !draft.original_lyrics.trim() ||
    !key.value.trim() ||
    (editing.value && draft.version == null)
  )
    return
  saving.value = true
  errorMessage.value = ''
  rejectedKey.value = false
  titleError.value = ''
  try {
    const saved = await saveLyrics(id, { ...draft }, key.value.trim())
    if (props.song !== song) return
    if (titleChanged.value && titleAnswers.value) {
      const current = titleAnswers.value
      try {
        titleAnswers.value = await saveTitleAnswers(
          current.recording_id,
          {
            version: current.version,
            clean_title: current.clean_title,
            ko_translation: title.ko_translation.trim() || null,
            ko_reading: title.ko_reading.trim() || null,
            ko_hanja: current.ko_hanja,
            aliases: current.aliases,
          },
          key.value.trim(),
        )
      } catch (err) {
        // The lyrics are saved; keep the dialog open so the title can be retried.
        draft.version = saved.version
        readExisting.value = true
        titleError.value = `가사는 저장했지만 제목은 저장하지 못했어요. ${
          err instanceof Error ? err.message : ''
        }`
        return
      }
    }
    emit('saved', song, saved)
  } catch (err) {
    if (props.song !== song) return
    conflicting.value = err instanceof ApiError && err.status === 409
    rejectedKey.value = err instanceof ApiError && err.status === 403
    errorMessage.value = err instanceof Error ? err.message : '가사를 저장하지 못했어요.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    :open="Boolean(song && recordingId)"
    @update:open="
      (open) => {
        if (!open && !saving) emit('close')
      }
    "
  >
    <DialogContent
      class="max-h-[min(92dvh,54rem)] grid-rows-[auto_minmax(0,1fr)] sm:max-w-2xl"
      :show-close-button="!saving"
    >
      <DialogHeader class="pr-8">
        <DialogTitle>{{ editing ? '가사 수정' : '가사 등록' }}</DialogTitle>
        <DialogDescription>
          {{ song?.title_ko || song?.title }} · {{ song?.artist_name }}
        </DialogDescription>
      </DialogHeader>
      <div class="overflow-y-auto px-1">
        <ResourceState
          v-if="editing && (loading || error)"
          :loading="loading"
          :error="error"
          @retry="reload"
        />
        <form v-else class="flex flex-col gap-5" @submit.prevent="submit">
          <FieldGroup>
            <div class="grid gap-3 rounded-xl border p-3">
              <p class="text-sm font-medium">
                제목
                <span class="ml-1 font-normal text-muted-foreground">{{ song?.title }}</span>
              </p>
              <Field>
                <FieldLabel for="original-lyrics-edit-title-translation">
                  제목 한국어 번역
                </FieldLabel>
                <Input
                  id="original-lyrics-edit-title-translation"
                  v-model="title.ko_translation"
                  :maxlength="300"
                  :disabled="saving || !titleAnswers"
                />
              </Field>
              <Field>
                <FieldLabel for="original-lyrics-edit-title-reading">제목 한글 발음</FieldLabel>
                <Input
                  id="original-lyrics-edit-title-reading"
                  v-model="title.ko_reading"
                  :maxlength="300"
                  :disabled="saving || !titleAnswers"
                />
              </Field>
              <FieldDescription>
                같이 맞추기 정답과 곡 카드의 제목 옆에 함께 쓰여요.
              </FieldDescription>
            </div>
            <Field>
              <FieldLabel for="original-lyrics-edit-text">원문 가사</FieldLabel>
              <Textarea
                id="original-lyrics-edit-text"
                v-model="draft.original_lyrics"
                required
                :maxlength="12000"
                rows="6"
                :disabled="saving"
              />
            </Field>
            <FieldDescription>
              한글 발음과 한국어 번역은 비워 둬도 등록돼요. 입력할 때는 원문과 같은 줄에 맞춰
              주세요.
            </FieldDescription>
            <Field>
              <FieldLabel for="original-lyrics-edit-pronunciation">한글 발음</FieldLabel>
              <Textarea
                id="original-lyrics-edit-pronunciation"
                v-model="draft.pronunciation_ko"
                :maxlength="12000"
                rows="5"
                :disabled="saving"
              />
            </Field>
            <Field>
              <FieldLabel for="original-lyrics-edit-translation">한국어 번역</FieldLabel>
              <Textarea
                id="original-lyrics-edit-translation"
                v-model="draft.translation_ko"
                :maxlength="12000"
                rows="5"
                :disabled="saving"
              />
            </Field>

            <Field :data-invalid="rejectedKey || undefined">
              <FieldLabel for="original-lyrics-edit-key">편집 키</FieldLabel>
              <Input
                id="original-lyrics-edit-key"
                v-model="key"
                type="password"
                autocomplete="off"
                required
                :aria-invalid="rejectedKey"
                :disabled="saving"
              />
            </Field>
          </FieldGroup>
          <p v-if="titleError" role="alert" class="text-sm text-destructive">{{ titleError }}</p>
          <p v-if="errorMessage" role="alert" class="text-sm text-destructive">
            {{ errorMessage }}
          </p>
          <DialogFooter>
            <Button type="button" variant="outline" :disabled="saving" @click="emit('close')">
              취소
            </Button>
            <Button v-if="conflicting" type="button" @click="refreshLyrics">
              최신 가사 불러오기
            </Button>
            <Button
              v-else
              type="submit"
              :disabled="
                saving ||
                !draft.original_lyrics.trim() ||
                !key.trim() ||
                (editing && draft.version == null)
              "
            >
              {{ saving ? '저장 중' : editing ? '수정 저장' : '가사 등록' }}
            </Button>
          </DialogFooter>
        </form>
      </div>
    </DialogContent>
  </Dialog>
</template>
