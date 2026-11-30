<script setup lang="ts">
  import Card from '@/components/Card.vue'
  import ResultCardAction from '@/components/ResultCardAction.vue'
  import SearchExcerpt from '@/components/SearchExcerpt.vue'
  import type { LawSearchResult } from '@/types/search'

  defineProps<{ result: LawSearchResult }>()
</script>

<template>
  <article :aria-labelledby="`${result.id}-title`">
    <Card
      class="grid grid-cols-1 items-center gap-dw-4v px-dw-6v py-5 sm:grid-cols-[minmax(0,1fr)_auto]"
    >
      <div class="flex flex-col gap-2.5">
        <div class="flex flex-wrap items-start gap-2">
          <span class="dw-badge dw-badge--info">{{ result.kind }}</span>
          <span v-if="result.commission" class="dw-badge">
            {{ result.commission }}
          </span>
        </div>

        <h3
          :id="`${result.id}-title`"
          class="text-xl leading-7 font-bold text-(--dw-texte-titre)"
        >
          {{ result.title }}
        </h3>

        <p class="dw-loi text-(--dw-texte-defaut)">
          <SearchExcerpt :segments="result.excerpt" />
        </p>

        <p v-if="result.metadata" class="dw-text-xs text-(--dw-texte-mention)">
          {{ result.metadata }}
        </p>
      </div>

      <ResultCardAction :label="result.title" class="sm:justify-self-end" />
    </Card>
  </article>
</template>
