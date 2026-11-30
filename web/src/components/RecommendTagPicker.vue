<script setup lang="ts">
import type { RecommendOptions, RecommendTag } from '@/api/recommend'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'

// One multi-select row per tag group (장르·사운드·에너지·감정·연주). Same group = OR, across groups = AND.
// 연주(히키가타리) matches performances in 弾き語り streams rather than a song tag.
const props = defineProps<{
  options: RecommendOptions
  size?: 'default' | 'sm'
}>()
const model = defineModel<RecommendTag[]>({ required: true })
function update(group: string, values: unknown) {
  const inGroup = new Set(props.options.tags.filter((t) => t.group === group).map((t) => t.value))
  model.value = [...model.value.filter((tag) => !inGroup.has(tag)), ...(values as RecommendTag[])]
}
</script>

<template>
  <div class="tag-picker">
    <div
      v-for="group in options.groups"
      :key="group.value"
      class="tag-picker-row"
      :data-recommend-tone="group.value"
    >
      <span class="tag-picker-label recommend-tone-label">{{ group.label }}</span>
      <ToggleGroup
        type="multiple"
        variant="outline"
        :spacing="1.5"
        :size="size"
        class="tag-picker-items"
        :model-value="
          model.filter((tag) =>
            options.tags.some((t) => t.value === tag && t.group === group.value),
          )
        "
        :aria-label="group.label"
        @update:model-value="(values) => update(group.value, values)"
      >
        <ToggleGroupItem
          v-for="tag in options.tags.filter((t) => t.group === group.value && t.song_count > 0)"
          :key="tag.value"
          :value="tag.value"
          class="recommend-choice px-2"
        >
          {{ tag.label }}
        </ToggleGroupItem>
      </ToggleGroup>
    </div>
  </div>
</template>

<style scoped>
.tag-picker {
  display: grid;
  gap: 12px;
}
.tag-picker-row {
  display: grid;
  grid-template-columns: 42px minmax(0, 1fr);
  align-items: start;
  gap: 8px;
}
.tag-picker-label {
  padding-block: 6px;
  font-size: 12px;
  font-weight: 500;
}
.tag-picker-items {
  flex-wrap: wrap;
  justify-content: flex-start;
}
</style>
