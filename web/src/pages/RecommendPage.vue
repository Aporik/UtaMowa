<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { refDebounced } from '@vueuse/core'
import { Check, ListMusic, Search, Tags, X } from '@lucide/vue'
import { api } from '@/api/client'
import type { Artist } from '@/api/types'
import {
  recommendApi,
  type RecommendMode,
  type RecommendSong,
  type RecommendSource,
  type UtawakuTag,
} from '@/api/recommend'
import { useResource } from '@/composables/useResource'
import { displayName } from '@/lib/display-name'
import ArtistAvatar from '@/components/ArtistAvatar.vue'
import ResourceState from '@/components/ResourceState.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Field, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import RecommendTagPicker from '@/components/RecommendTagPicker.vue'
import UtawakuTraits from '@/components/UtawakuTraits.vue'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'

const MAX_SONGS = 30
const PAGE = 24
const route = useRoute()
const router = useRouter()
const view = computed(() => (route.query.view === 'songs' ? 'songs' : 'tags'))
function changeView(value: string | number) {
  router.replace({ query: { ...route.query, view: value === 'songs' ? 'songs' : undefined } })
}

// Which history ranks singers: live karaoke (우타와꾸) or official cover videos. Kept in the URL.
const SOURCES: { value: RecommendSource; label: string; unit: string; intro: string }[] = [
  {
    value: 'utawaku',
    label: '우타와꾸',
    unit: '가창',
    intro: '우타와꾸에서 자주 부른 곡을 기준으로',
  },
  {
    value: 'cover',
    label: '커버곡',
    unit: '커버',
    intro: '공식 채널에 올린 커버 영상(제목으로 곡을 찾은 영상)을 기준으로',
  },
]
const source = computed<RecommendSource>(() => (route.query.source === 'cover' ? 'cover' : 'utawaku'))
const sourceInfo = computed(() => SOURCES.find((item) => item.value === source.value)!)
function changeSource(value: unknown) {
  if (!value) return
  router.replace({ query: { ...route.query, source: value === 'cover' ? 'cover' : undefined } })
}
const { data: options, loading: optionsLoading, error: optionsError, reload: reloadOptions } =
  useResource((signal) => recommendApi.options(source.value, signal), [source])
const { data: artists } = useResource((signal) => api.artists(signal))
const artistById = computed(() => new Map((artists.value ?? []).map((a: Artist) => [a.id, a])))
const tagLabel = computed(
  () => new Map((options.value?.tags ?? []).map((tag) => [tag.value, tag.label])),
)

const agency = ref('all')
const tags = ref<UtawakuTag[]>([])
const picked = ref<RecommendSong[]>([])
const pickedIds = computed(() => new Set(picked.value.map((song) => song.song_id)))

// Song picker: popular songs first, optional search and tag narrowing.
const q = ref('')
const debouncedQ = refDebounced(q, 300)
const pickerTags = ref<UtawakuTag[]>([])
const songItems = ref<RecommendSong[]>([])
const songTotal = ref(0)
const songsLoading = ref(false)
const songsError = ref('')
async function loadSongs(reset: boolean) {
  songsLoading.value = true
  songsError.value = ''
  try {
    const page = await recommendApi.songs(
      source.value,
      debouncedQ.value.trim(),
      pickerTags.value,
      reset ? 0 : songItems.value.length,
      PAGE,
    )
    songItems.value = reset ? page.items : [...songItems.value, ...page.items]
    songTotal.value = page.total
  } catch (e) {
    songsError.value = e instanceof Error ? e.message : '곡을 불러오지 못했어요.'
  } finally {
    songsLoading.value = false
  }
}
watch([debouncedQ, pickerTags, source], () => loadSongs(true), { immediate: true })
function toggleSong(song: RecommendSong) {
  if (pickedIds.value.has(song.song_id))
    picked.value = picked.value.filter((item) => item.song_id !== song.song_id)
  else if (picked.value.length < MAX_SONGS) picked.value = [...picked.value, song]
}

// 전문형: share of the chosen tags. 다재다능형: also rewards repertoires close to the overall mix;
// with no tag chosen it lists the most evenly spread singers.
const mode = ref<RecommendMode>('specialist')
const MODES: { value: RecommendMode; label: string; hint: string }[] = [
  { value: 'specialist', label: '전문형', hint: '고른 태그의 곡을 유독 많이 부르는 아티스트' },
  { value: 'versatile', label: '다재다능형', hint: '고른 태그도 부르면서 여러 장르를 고르게 부르는 아티스트' },
]
const activeInput = computed(() =>
  view.value === 'songs'
    ? { songIds: picked.value.map((song) => song.song_id), agency: agency.value, source: source.value }
    : { tags: tags.value, agency: agency.value, mode: mode.value, source: source.value },
)
const hasInput = computed(() =>
  view.value === 'songs'
    ? picked.value.length > 0
    : tags.value.length > 0 || mode.value === 'versatile',
)
const {
  data: result,
  loading: resultLoading,
  error: resultError,
  reload: reloadResult,
} = useResource(
  (signal) => (hasInput.value ? recommendApi.artists(activeInput.value, signal) : Promise.resolve(null)),
  [() => JSON.stringify(activeInput.value)],
)
const percent = (value: number) => `${Math.round(value * 100)}%`
const countUnit = computed(() => (source.value === 'cover' ? '개' : '회'))
</script>

<template>
  <div class="page-container page-enter recommend-page">
    <div class="page-heading">
      <h1>아티스트 추천</h1>
      <p>
        {{ sourceInfo.intro }}, 고른 장르나 곡을 많이 부르는 아티스트를 추천해요.
        <Badge variant="outline" class="ml-1">테스트</Badge>
      </p>
    </div>

    <ResourceState
      :loading="optionsLoading"
      :error="optionsError"
      @retry="reloadOptions"
    />
    <div class="recommend-source">
      <ToggleGroup
        type="single"
        variant="outline"
        :model-value="source"
        aria-label="추천 기준 기록"
        @update:model-value="changeSource"
      >
        <ToggleGroupItem v-for="item in SOURCES" :key="item.value" :value="item.value">
          {{ item.label }}
        </ToggleGroupItem>
      </ToggleGroup>
      <span v-if="options" class="recommend-note">
        추천 후보 {{ options.candidate_count }}명 (곡을 찾은 {{ sourceInfo.unit }}
        {{ options.min_count }}{{ source === 'cover' ? '개' : '회' }} 이상)
        <template v-if="source === 'cover' && options.covers">
          · 커버 {{ options.covers }}개 중 {{ options.matched_covers }}개의 곡을 찾았어요
        </template>
      </span>
    </div>
    <template v-if="options">
      <FieldGroup class="mb-6 max-w-xs">
        <Field>
          <FieldLabel for="recommend-agency">소속사</FieldLabel>
          <NativeSelect id="recommend-agency" v-model="agency">
            <NativeSelectOption value="all">전체</NativeSelectOption>
            <NativeSelectOption value="independent">개인세</NativeSelectOption>
            <NativeSelectOption v-for="name in options.agencies" :key="name" :value="name">
              {{ name }}
            </NativeSelectOption>
          </NativeSelect>
        </Field>
      </FieldGroup>

      <Tabs :model-value="view" @update:model-value="changeView">
        <TabsList variant="line" class="mb-6">
          <TabsTrigger value="tags"><Tags />장르로 추천</TabsTrigger>
          <TabsTrigger value="songs"><ListMusic />곡으로 추천</TabsTrigger>
        </TabsList>

        <TabsContent value="tags">
          <p class="recommend-hint">
            같은 줄에서 여러 개를 고르면 그중 하나만 맞아도 되고, 여러 줄(장르·에너지·감정)을
            함께 고르면 모두 맞는 곡일수록 크게 반영해요.
          </p>
          <RecommendTagPicker v-model="tags" :options="options" show-counts />
          <div class="recommend-mode">
            <span class="recommend-mode-label">추천 기준</span>
            <ToggleGroup
              type="single"
              variant="outline"
              :model-value="mode"
              aria-label="추천 기준"
              @update:model-value="(value) => value && (mode = value as RecommendMode)"
            >
              <ToggleGroupItem v-for="option in MODES" :key="option.value" :value="option.value">
                {{ option.label }}
              </ToggleGroupItem>
            </ToggleGroup>
            <span class="recommend-note">
              {{ MODES.find((option) => option.value === mode)?.hint }}
              <template v-if="mode === 'versatile' && !tags.length">
                — 태그 없이도 볼 수 있어요.</template
              >
            </span>
          </div>
          <p class="recommend-note">
            장르 자료: {{ options.tag_source }} · 분류된 곡 {{ options.tagged_song_count }}곡
          </p>
        </TabsContent>

        <TabsContent value="songs">
          <p class="recommend-hint">
            좋아하는 곡을 골라 주세요(최대 {{ MAX_SONGS }}곡). 많은 사람이 부르는 곡보다 드물게
            불리는 곡을 자주 부를수록 점수가 높아요.
          </p>
          <div v-if="picked.length" class="recommend-picked" aria-label="선택한 곡">
            <Button
              v-for="song in picked"
              :key="song.song_id"
              size="sm"
              variant="secondary"
              @click="toggleSong(song)"
            >
              {{ displayName(song.title, song.title_ko) }}
              <X />
            </Button>
            <Button size="sm" variant="ghost" @click="picked = []">모두 해제</Button>
          </div>
          <div class="recommend-search">
            <Search class="size-4 text-muted-foreground" />
            <Input v-model="q" placeholder="곡명·원곡 가수 검색" aria-label="곡 검색" />
          </div>
          <RecommendTagPicker v-model="pickerTags" :options="options" size="sm" class="mb-4" />
          <p v-if="songsError" class="text-destructive text-sm">{{ songsError }}</p>
          <ul class="recommend-song-list">
            <li v-for="song in songItems" :key="song.song_id">
              <button
                type="button"
                class="recommend-song"
                :data-selected="pickedIds.has(song.song_id)"
                :aria-pressed="pickedIds.has(song.song_id)"
                :disabled="!pickedIds.has(song.song_id) && picked.length >= MAX_SONGS"
                @click="toggleSong(song)"
              >
                <span class="recommend-check"><Check v-if="pickedIds.has(song.song_id)" /></span>
                <span class="min-w-0 flex-1">
                  <span class="recommend-song-title">
                    {{ displayName(song.title, song.title_ko) }}
                  </span>
                  <span class="recommend-song-meta">
                    {{ song.artist_name || '원곡 가수 미상' }} · {{ sourceInfo.unit }}
                    {{ song.performance_count }}{{ countUnit }} ·
                    {{ song.singer_count }}명
                  </span>
                </span>
                <span class="recommend-song-tags">
                  <Badge v-for="tag in song.tags" :key="tag" variant="outline">
                    {{ tagLabel.get(tag) }}
                  </Badge>
                </span>
              </button>
            </li>
          </ul>
          <Button
            v-if="songItems.length < songTotal"
            variant="outline"
            class="mt-4"
            :disabled="songsLoading"
            @click="loadSongs(false)"
          >
            더보기 ({{ songItems.length }}/{{ songTotal }})
          </Button>
          <p v-else-if="!songsLoading && !songItems.length" class="recommend-hint">
            검색 결과가 없어요.
          </p>
        </TabsContent>
      </Tabs>

      <section class="recommend-results" aria-label="추천 결과">
        <h2>추천 아티스트</h2>
        <p v-if="!hasInput" class="recommend-hint">
          {{ view === 'songs' ? '곡을 하나 이상 골라 주세요.' : '장르를 하나 이상 골라 주세요.' }}
        </p>
        <ResourceState
          v-else
          :loading="resultLoading"
          :error="resultError"
          :empty="!!result && !result.items.length"
          title="조건에 맞는 아티스트가 없어요"
          description="다른 장르나 곡을 골라 보세요."
          @retry="reloadResult"
        />
        <ol v-if="hasInput && result?.items.length" class="recommend-grid">
          <li v-for="(item, index) in result.items" :key="item.artist_id" class="recommend-card">
            <RouterLink :to="`/artists/${item.artist_id}`" class="recommend-artist">
              <span class="recommend-rank">{{ index + 1 }}</span>
              <ArtistAvatar
                class="size-12"
                :artist="
                  artistById.get(item.artist_id) ?? {
                    name: item.name,
                    image: '',
                    roman: '',
                  }
                "
              />
              <span class="min-w-0">
                <strong>{{ displayName(item.name, item.name_ko) }}</strong>
                <span class="recommend-song-meta">{{ item.agency ?? '개인세' }}</span>
              </span>
            </RouterLink>
            <UtawakuTraits
              :feature-tags="item.feature_tags"
              :balanced="item.balanced"
              label="특징"
            />
            <div class="recommend-meter" :aria-label="`일치도 ${percent(item.score)}`">
              <span :style="{ width: percent(item.score) }" />
            </div>
            <p class="recommend-song-meta">
              일치도 {{ percent(item.score) }} · 곡을 찾은 {{ sourceInfo.unit }}
              {{ item.total_performances }}{{ countUnit }} 중 {{ item.matched_performances
              }}{{ countUnit }}({{ percent(item.match_share) }})
            </p>
            <ul class="recommend-uses">
              <li v-for="song in item.top_songs" :key="song.song_id">
                <span class="truncate" :title="`${displayName(song.title, song.title_ko)} · ${song.artist_name}`">
                  {{ displayName(song.title, song.title_ko) }}
                </span>
                <!-- A singer usually uploads one cover per song, so counts add nothing there. -->
                <span v-if="source !== 'cover'" class="text-muted-foreground">
                  {{ song.count }}{{ countUnit }}
                </span>
              </li>
            </ul>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
.recommend-hint {
  color: var(--muted-foreground);
  font-size: 14px;
  margin-bottom: 16px;
}
.recommend-source {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}
.recommend-source .recommend-note {
  margin-top: 0;
}
.recommend-mode {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
}
.recommend-mode .recommend-note {
  margin-top: 0;
}
.recommend-mode-label {
  flex: none;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 500;
  color: var(--muted-foreground);
}
.recommend-note {
  color: var(--muted-foreground);
  font-size: 12px;
  margin-top: 12px;
}
.recommend-tags {
  flex-wrap: wrap;
  justify-content: flex-start;
}
.recommend-picked {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}
.recommend-search {
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: 420px;
  margin-bottom: 12px;
}
.recommend-song-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
  gap: 8px;
}
.recommend-song {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  text-align: left;
  transition: border-color 150ms ease, background-color 150ms ease;
}
.recommend-song:hover:not(:disabled) {
  background: var(--accent);
}
.recommend-song:disabled {
  opacity: 0.5;
}
.recommend-song[data-selected='true'] {
  border-color: var(--primary);
  background: color-mix(in oklab, var(--primary) 8%, transparent);
}
.recommend-check {
  display: grid;
  place-items: center;
  flex: none;
  width: 20px;
  height: 20px;
  border: 1px solid var(--border);
  border-radius: 6px;
}
.recommend-check :deep(svg) {
  width: 14px;
  height: 14px;
}
.recommend-song-title {
  display: block;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.recommend-song-meta {
  display: block;
  color: var(--muted-foreground);
  font-size: 12px;
}
.recommend-song-tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
  max-width: 40%;
}
.recommend-results {
  margin-top: 40px;
}
.recommend-results h2 {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 16px;
}
.recommend-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr));
  gap: 16px;
}
.recommend-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.recommend-artist {
  display: flex;
  align-items: center;
  gap: 12px;
}
.recommend-rank {
  font-size: 13px;
  font-weight: 600;
  color: var(--muted-foreground);
  width: 18px;
}
.recommend-meter {
  height: 6px;
  border-radius: 999px;
  background: var(--muted);
  overflow: hidden;
}
.recommend-meter span {
  display: block;
  height: 100%;
  background: var(--primary);
}
.recommend-uses {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
}
.recommend-uses li {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
</style>
