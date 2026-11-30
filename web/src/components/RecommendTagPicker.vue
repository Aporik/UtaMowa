<script setup lang="ts">
import type { RecommendOptions, UtawakuTag } from '@/api/recommend'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'

// One multi-select row per tag group (장르·사운드·에너지·감정). Same group = OR, across groups = AND.
const props = defineProps<{
  options: RecommendOptions
  showCounts?: boolean
  size?: 'default' | 'sm'
}>()
const model = defineModel<UtawakuTag[]>({ required: true })
function update(group: string, values: unknown) {
  const inGroup = new Set(props.options.tags.filter((t) => t.group === group).map((t) => t.value))
  model.value = [...model.value.filter((tag) => !inGroup.has(tag)), ...(values as UtawakuTag[])]
}
</script>

<template>
  <div class="tag-picker">
    <div v-for="group in options.groups" :key="group.value" class="tag-picker-row">
      <span class="tag-picker-label">{{ group.label }}</span>
      <ToggleGroup
        type="multiple"
        variant="outline"
        :size="size"
        class="tag-picker-items"
        :model-value="model.filter((tag) => options.tags.some((t) => t.value === tag && t.group === group.value))"
        :aria-label="group.label"
        @update:model-value="(values) => update(group.value, values)"
      >
        <ToggleGroupItem
          v-for="tag in options.tags.filter((t) => t.group === group.value && t.song_count > 0)"
          :key="tag.value"
          :value="tag.value"
        >
          {{ tag.label }}
          <span v-if="showCounts" class="text-muted-foreground">{{ tag.song_count }}</span>
        </ToggleGroupItem>
      </ToggleGroup>
    </div>
  </div>
</template>

<style scoped>
.tag-picker {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.tag-picker-row {
  display: flex;
  align-items: center;
  gap: 12px;
}
.tag-picker-label {
  flex: none;
  width: 48px;
  font-size: 13px;
  font-weight: 500;
  color: var(--muted-foreground);
}
.tag-picker-items {
  flex-wrap: wrap;
  justify-content: flex-start;
}
@media (max-width: 640px) {
  .tag-picker-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
  }
}
</style>
