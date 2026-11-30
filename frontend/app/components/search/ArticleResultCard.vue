<script setup lang="ts">
  import Badge from '@/components/core/Badge.vue'
  import SearchExcerpt from '@/components/search/SearchExcerpt.vue'
  import ResultCard from '@/components/search/ResultCard.vue'
  import ResultCardAction from '@/components/search/ResultCardAction.vue'
  import type { ArticleSearchResult } from '@/types/search'

  defineProps<{
    result: ArticleSearchResult
    position?: 'first' | 'middle' | 'last' | 'single'
  }>()
</script>

<template>
  <ResultCard :result-id="result.id" :position="position">
    <div class="flex flex-col gap-1">
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <h3
          :id="`${result.id}-title`"
          class="flex flex-wrap items-baseline gap-x-2 text-base leading-6 font-bold"
        >
          <span class="text-(--dw-texte-accent)">{{ result.number }}</span>
          <span class="text-(--dw-texte-titre)">{{ result.title }}</span>
        </h3>
        <span class="dw-text-xs text-(--dw-texte-mention)">
          {{ result.lawTitle }}
        </span>
      </div>

      <p class="text-sm leading-6 text-(--dw-texte-defaut)">
        <SearchExcerpt :segments="result.excerpt" />
      </p>

      <div
        v-if="result.status || result.summary"
        class="flex flex-wrap items-center gap-x-2 gap-y-1 dw-text-xs text-(--dw-texte-mention)"
      >
        <p v-if="result.status">{{ result.status }}</p>
        <p v-if="result.summary" class="italic">{{ result.summary }}</p>
      </div>
    </div>

    <template #details>
      <span
        v-if="result.amendmentCount !== undefined"
        class="dw-text-sm font-bold text-(--dw-texte-defaut)"
      >
        {{ result.amendmentCount }} amendements
      </span>
      <Badge v-if="result.upcomingCount !== undefined" variant="warning" pill>
        {{ result.upcomingCount }} à venir
      </Badge>
    </template>

    <template #action>
      <ResultCardAction :label="result.number" />
    </template>
  </ResultCard>
</template>
