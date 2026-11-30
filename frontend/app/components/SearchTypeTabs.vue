<script setup lang="ts">
  import { computed } from 'vue'
  import type { SearchCounts, SearchFilter } from '@/types/search'

  const props = defineProps<{
    query: string
    selected: SearchFilter
    total: number
    counts: SearchCounts
  }>()

  const tabs = computed(() => [
    { type: 'all' as const, label: 'Tout', count: props.total },
    { type: 'law' as const, label: 'Textes de loi', count: props.counts.law },
    {
      type: 'article' as const,
      label: 'Articles',
      count: props.counts.article
    },
    {
      type: 'amendment' as const,
      label: 'Amendements',
      count: props.counts.amendment
    }
  ])
</script>

<template>
  <nav aria-label="Types de résultats" class="flex flex-wrap gap-2">
    <NuxtLink
      v-for="tab in tabs"
      :key="tab.type"
      :to="{ path: '/search', query: { q: query, type: tab.type } }"
      :aria-current="selected === tab.type ? 'page' : undefined"
      :class="[
        'dw-tag transition-colors hover:bg-(--dw-fond-selection)',
        selected === tab.type &&
          'dw-tag--selectionne hover:bg-(--dw-fond-action)'
      ]"
      :data-testid="`tab-${tab.type}`"
    >
      <UIcon
        v-if="selected === tab.type"
        name="i-lucide-check"
        aria-hidden="true"
        class="size-3.5"
      />
      {{ tab.label }} - {{ tab.count }}
    </NuxtLink>
  </nav>
</template>
