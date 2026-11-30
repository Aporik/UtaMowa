<script setup lang="ts">
import type { FeatureTag } from '@/api/recommend'
import { Badge } from '@/components/ui/badge'

// Feature tags of a singer's utawaku repertoire (estimated song tags, test stage).
defineProps<{ featureTags: FeatureTag[]; balanced: boolean; label?: string }>()
// label: '우타와꾸' or '커버' on the artist page (which history the traits came from).
const percent = (value: number) => `${Math.round(value * 100)}%`
</script>

<template>
  <ul
    v-if="featureTags.length || balanced"
    class="profile-genres"
    aria-label="노래 특징 태그"
    title="부른 곡(우타와꾸 가창 또는 커버 영상)의 태그 비율을 전체 아티스트 평균과 비교했습니다. 곡 태그는 검수 전 추정 자료입니다."
  >
    <li class="profile-genres-source">{{ label ?? '우타와꾸' }}</li>
    <li v-for="tag in featureTags" :key="tag.value">
      <Badge variant="secondary" :title="`부른 곡의 ${percent(tag.share)} · 평균의 ${tag.lift}배`">
        {{ tag.label }}
      </Badge>
    </li>
    <li v-if="!featureTags.length">
      <Badge variant="secondary">여러 장르를 고르게 불러요</Badge>
    </li>
  </ul>
</template>
