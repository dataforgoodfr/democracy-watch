<script setup lang="ts">
  import Badge from '@/components/core/Badge.vue'
  import SearchExcerpt from '@/components/search/SearchExcerpt.vue'
  import AmendmentStatusBadge from '@/components/search/AmendmentStatusBadge.vue'
  import ResultCard from '@/components/search/ResultCard.vue'
  import ResultCardAction from '@/components/search/ResultCardAction.vue'
  import type { AmendmentSearchResult } from '@/types/search'

  defineProps<{
    result: AmendmentSearchResult
    position?: 'first' | 'middle' | 'last' | 'single'
  }>()
</script>

<template>
  <ResultCard :result-id="result.id" :position="position">
    <div class="flex flex-col gap-1">
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
        <h3
          :id="`${result.id}-title`"
          class="flex flex-wrap items-center gap-x-2 text-base leading-6 font-bold"
        >
          <span class="text-(--dw-texte-titre)">{{ result.number }}</span>
          <span
            aria-hidden="true"
            class="size-2.5 shrink-0 rounded-full bg-(--dw-texte-accent)"
          />
          <span class="text-(--dw-texte-accent)" :title="result.authors">
            {{ result.group }}
          </span>
        </h3>
        <span
          v-if="result.parties"
          class="dw-text-xs text-(--dw-texte-mention)"
        >
          {{ result.parties }}
        </span>
        <span class="dw-text-xs text-(--dw-texte-mention)">
          {{ result.lawTitle }} - {{ result.articleReference }}
        </span>
      </div>

      <p class="text-sm leading-6 text-(--dw-texte-defaut)">
        <SearchExcerpt :segments="result.excerpt" />
      </p>

      <Badge v-if="result.duplicateLabel" variant="info" pill class="w-fit">
        {{ result.duplicateLabel }}
      </Badge>

      <div
        v-if="result.commission || result.opinions || result.summary"
        class="flex flex-wrap items-center gap-x-2 gap-y-1 dw-text-xs"
      >
        <p v-if="result.commission" class="text-(--dw-texte-mention)">
          {{ result.commission }}
        </p>
        <p v-if="result.commission && result.opinions" aria-hidden="true">-</p>
        <p v-if="result.opinions" class="text-(--dw-texte-defaut)">
          {{ result.opinions }}
        </p>
        <p v-if="result.summary" class="text-(--dw-texte-mention) italic">
          {{ result.summary }}
        </p>
      </div>
    </div>

    <template #details>
      <AmendmentStatusBadge v-if="result.status" :status="result.status" />
    </template>

    <template #action>
      <ResultCardAction :label="`l'amendement ${result.number}`" />
    </template>
  </ResultCard>
</template>
