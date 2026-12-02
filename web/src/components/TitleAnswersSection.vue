<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { Pencil } from '@lucide/vue'
import { ApiError } from '@/api/http'
import { loadTitleAnswers, saveTitleAnswers, type TitleAnswers } from '@/api/title-answers'
import { useResource } from '@/composables/useResource'
import { Button } from '@/components/ui/button'
import { Field, FieldDescription, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

// Title quiz (같이 맞추기) answers shown under the lyrics. Holders of the editor key can fix them in place.
const props = defineProps<{ recordingId: number }>()
const { data, loading, error, reload } = useResource(
  (signal) => loadTitleAnswers(props.recordingId, signal),
  [() => props.recordingId],
)
const editing = ref(false)
const saving = ref(false)
const message = ref('')
const conflicting = ref(false)
const key = ref('')
const draft = reactive({
  clean_title: '',
  ko_translation: '',
  ko_reading: '',
  ko_hanja: '',
  aliases: '',
})

function fill(value: TitleAnswers) {
  Object.assign(draft, {
    clean_title: value.clean_title ?? '',
    ko_translation: value.ko_translation ?? '',
    ko_reading: value.ko_reading ?? '',
    ko_hanja: value.ko_hanja ?? '',
    aliases: value.aliases.join('\n'),
  })
}
watch(data, (value) => value && fill(value))
watch(
  () => props.recordingId,
  () => {
    editing.value = false
    message.value = ''
    conflicting.value = false
  },
)

function startEdit() {
  if (data.value) fill(data.value)
  message.value = ''
  conflicting.value = false
  editing.value = true
}

async function submit() {
  if (!data.value) return
  saving.value = true
  message.value = ''
  try {
    const saved = await saveTitleAnswers(
      data.value.recording_id,
      {
        version: data.value.version,
        clean_title: draft.clean_title || null,
        ko_translation: draft.ko_translation || null,
        ko_reading: draft.ko_reading || null,
        ko_hanja: draft.ko_hanja || null,
        aliases: draft.aliases
          .split(/\r?\n/)
          .map((v) => v.trim())
          .filter(Boolean),
      },
      key.value,
    )
    data.value = saved
    editing.value = false
  } catch (e) {
    message.value = e instanceof Error ? e.message : '정답을 저장하지 못했어요.'
    conflicting.value = e instanceof ApiError && e.status === 409
  } finally {
    saving.value = false
  }
}

function refresh() {
  conflicting.value = false
  message.value = ''
  editing.value = false
  reload()
}
</script>

<template>
  <section class="title-answers" aria-label="같이 맞추기 정답">
    <header class="title-answers-head">
      <h4>
        맞추기 정답
        <span class="title-answers-badge">{{ data?.edited ? '수정됨' : '검수 전' }}</span>
      </h4>
      <Button
        v-if="data && !editing"
        variant="ghost"
        size="sm"
        aria-label="맞추기 정답 수정"
        @click="startEdit"
      >
        <Pencil />
        수정
      </Button>
    </header>
    <p v-if="loading" class="title-answers-note">불러오는 중…</p>
    <p v-else-if="error" class="title-answers-note">
      정답을 불러오지 못했어요.
      <button type="button" class="underline" @click="reload">다시 시도</button>
    </p>
    <dl v-else-if="data && !editing" class="title-answers-list">
      <dt>제목</dt>
      <dd>{{ data.clean_title || data.title }}</dd>
      <dt>번역</dt>
      <dd>{{ data.ko_translation || '—' }}</dd>
      <dt>독음</dt>
      <dd>{{ data.ko_reading || '—' }}</dd>
      <template v-if="data.ko_hanja">
        <dt>한자음</dt>
        <dd>{{ data.ko_hanja }}</dd>
      </template>
      <dt>별칭</dt>
      <dd>{{ data.aliases.length ? data.aliases.join(' · ') : '—' }}</dd>
    </dl>
    <form v-else-if="data" class="title-answers-form" @submit.prevent="submit">
      <FieldGroup>
        <Field>
          <FieldLabel for="title-answers-clean">제목(부제 제외)</FieldLabel>
          <Input
            id="title-answers-clean"
            v-model="draft.clean_title"
            maxlength="300"
            :placeholder="data.title"
          />
        </Field>
        <Field>
          <FieldLabel for="title-answers-translation">한국어 번역</FieldLabel>
          <Input id="title-answers-translation" v-model="draft.ko_translation" maxlength="300" />
        </Field>
        <Field>
          <FieldLabel for="title-answers-reading">한글 독음</FieldLabel>
          <Input id="title-answers-reading" v-model="draft.ko_reading" maxlength="300" />
        </Field>
        <Field>
          <FieldLabel for="title-answers-hanja">한자음(한자 제목만)</FieldLabel>
          <Input id="title-answers-hanja" v-model="draft.ko_hanja" maxlength="300" />
        </Field>
        <Field>
          <FieldLabel for="title-answers-aliases">별칭</FieldLabel>
          <Textarea id="title-answers-aliases" v-model="draft.aliases" rows="3" />
          <FieldDescription>한 줄에 하나씩, 최대 20개. 채팅 정답으로 인정돼요.</FieldDescription>
        </Field>
        <Field>
          <FieldLabel for="title-answers-key">편집 키</FieldLabel>
          <Input id="title-answers-key" v-model="key" type="password" autocomplete="off" required />
        </Field>
      </FieldGroup>
      <p v-if="message" role="alert" class="text-sm text-destructive">{{ message }}</p>
      <div class="title-answers-actions">
        <Button
          type="button"
          variant="outline"
          size="sm"
          :disabled="saving"
          @click="editing = false"
        >
          취소
        </Button>
        <Button v-if="conflicting" type="button" size="sm" @click="refresh">
          최신 내용 불러오기
        </Button>
        <Button v-else type="submit" size="sm" :disabled="saving || !key">
          {{ saving ? '저장 중…' : '저장' }}
        </Button>
      </div>
    </form>
  </section>
</template>
