<script setup lang="ts">
  import Badge from '@/components/core/Badge.vue'
  import Card from '@/components/core/Card.vue'
  import ResultCardAction from '@/components/search/ResultCardAction.vue'
  import SearchExcerpt from '@/components/search/SearchExcerpt.vue'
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
          <Badge variant="info">{{ result.kind }}</Badge>
          <Badge v-if="result.commission">
            {{ result.commission }}
          </Badge>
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
