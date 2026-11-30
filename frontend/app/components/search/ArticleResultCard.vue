<script setup lang="ts">
  import SearchExcerpt from '@/components/SearchExcerpt.vue'
  import ResultCard from '@/components/ResultCard.vue'
  import ResultCardAction from '@/components/ResultCardAction.vue'
  import type { ArticleSearchResult } from '@/types/search'

  defineProps<{ result: ArticleSearchResult }>()
</script>

<template>
  <ResultCard :result-id="result.id">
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
      <span
        v-if="result.upcomingCount !== undefined"
        class="dw-badge dw-badge--avertissement rounded-dw-pilule px-dw-2v py-dw-1v"
      >
        {{ result.upcomingCount }} à venir
      </span>
    </template>

    <template #action>
      <ResultCardAction :label="result.number" />
    </template>
  </ResultCard>
</template>
