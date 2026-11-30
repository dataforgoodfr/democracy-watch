<script setup lang="ts">
  import { computed } from 'vue'
  import AmendmentResultCard from '@/components/AmendmentResultCard.vue'
  import ArticleResultCard from '@/components/ArticleResultCard.vue'
  import LawResultCard from '@/components/LawResultCard.vue'
  import SearchInfiniteScroll from '@/components/SearchInfiniteScroll.vue'
  import type { SearchCategory, SearchResult } from '@/types/search'

  const props = withDefaults(
    defineProps<{
      category: SearchCategory
      title: string
      query: string
      count: number
      results: SearchResult[]
      showViewAll?: boolean
      hasMore?: boolean
      loadingMore?: boolean
    }>(),
    {
      showViewAll: true,
      hasMore: false,
      loadingMore: false
    }
  )

  const emit = defineEmits<{ 'load-more': [] }>()
  const filterLink = computed(() => ({
    path: '/search',
    query: { q: props.query, type: props.category }
  }))
</script>

<template>
  <section
    :aria-labelledby="`search-section-${category}`"
    class="flex flex-col gap-3"
    :data-testid="`search-section-${category}`"
  >
    <header class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <h2
          :id="`search-section-${category}`"
          class="text-xl leading-7 font-bold text-(--dw-texte-titre)"
        >
          {{ title }}
        </h2>
        <span class="dw-badge rounded-dw-pilule">{{ count }}</span>
      </div>

      <NuxtLink
        v-if="showViewAll"
        :to="filterLink"
        class="inline-flex min-h-8 items-center gap-2 rounded-dw-sm px-3 py-1 text-sm leading-6 font-bold text-(--dw-texte-action) hover:bg-(--dw-fond-selection)"
        :aria-label="`Voir les ${count} résultats : ${title}`"
        :data-testid="`view-all-${category}`"
      >
        Voir les {{ count }}
        <UIcon name="i-lucide-arrow-right" aria-hidden="true" class="size-4" />
      </NuxtLink>
    </header>

    <ul class="flex flex-col" :data-testid="`results-${category}`">
      <li v-for="result in results" :key="result.id">
        <LawResultCard v-if="result.type === 'law'" :result="result" />
        <ArticleResultCard
          v-else-if="result.type === 'article'"
          :result="result"
        />
        <AmendmentResultCard v-else :result="result" />
      </li>
    </ul>

    <SearchInfiniteScroll
      v-if="!showViewAll"
      :has-more="hasMore"
      :loading="loadingMore"
      @load-more="emit('load-more')"
    />
  </section>
</template>
