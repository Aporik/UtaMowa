<script setup lang="ts">
import { Guitar } from '@lucide/vue'
import type { FeatureTag } from '@/api/recommend'
import { Badge } from '@/components/ui/badge'

// Feature tags of a singer's utawaku repertoire (estimated song tags, test stage), plus the
// hikigatari badge when many of their streams (or cover videos) are titled 弾き語り.
withDefaults(
  defineProps<{
    featureTags: FeatureTag[]
    balanced: boolean
    hikigatari?: boolean
    hikigatariShare?: number
    label?: string
    hideLabel?: boolean
  }>(),
  { hikigatari: false, hikigatariShare: 0, label: undefined },
)
// label: '우타와꾸' or '커버' on the artist page (which history the traits came from).
const percent = (value: number) => `${Math.round(value * 100)}%`
</script>

<template>
  <ul
    v-if="featureTags.length || balanced || hikigatari"
    class="profile-genres"
    aria-label="노래 특징 태그"
    title="부른 곡(우타와꾸 가창 또는 커버 영상)의 태그 비율을 전체 아티스트 평균과 비교했습니다. 곡 태그는 검수 전 추정 자료입니다."
  >
    <li v-if="!hideLabel" class="profile-genres-source">{{ label ?? '우타와꾸' }}</li>
    <li v-if="hikigatari">
      <Badge
        :title="`곡을 찾은 기록의 ${percent(hikigatariShare)}가 제목에 弾き語り가 있는 방송(커버는 영상)이에요`"
      >
        <Guitar data-icon="inline-start" />
        히키가타리
      </Badge>
    </li>
    <li v-for="tag in featureTags" :key="tag.value">
      <Badge variant="secondary" :title="`부른 곡의 ${percent(tag.share)} · 평균의 ${tag.lift}배`">
        {{ tag.label }}
      </Badge>
    </li>
    <li v-if="!featureTags.length && balanced">
      <Badge variant="secondary">여러 장르를 고르게 불러요</Badge>
    </li>
  </ul>
</template>
