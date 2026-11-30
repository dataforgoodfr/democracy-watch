<script setup lang="ts">
  import { computed } from 'vue'
  import AmendmentResultCard from '@/components/search/AmendmentResultCard.vue'
  import ArticleResultCard from '@/components/search/ArticleResultCard.vue'
  import LawResultCard from '@/components/search/LawResultCard.vue'
  import SearchInfiniteScroll from '@/components/search/SearchInfiniteScroll.vue'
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
  const resultPosition = (
    index: number
  ): 'first' | 'middle' | 'last' | 'single' => {
    if (props.results.length === 1) return 'single'
    if (index === 0) return 'first'
    if (index === props.results.length - 1) return 'last'
    return 'middle'
  }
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
        <CoreBadge pill>{{ count }}</CoreBadge>
      </div>

      <NuxtLink
        v-if="showViewAll"
        :to="filterLink"
        class="inline-flex min-h-8 items-center gap-2 text-sm leading-6 font-bold text-(--dw-texte-action) hover:underline"
        :aria-label="`Voir les ${count} résultats : ${title}`"
        :data-testid="`view-all-${category}`"
      >
        Voir les {{ count }}
        <UIcon name="i-lucide-arrow-right" aria-hidden="true" class="size-4" />
      </NuxtLink>
    </header>

    <ul
      class="flex flex-col"
      :class="{ 'gap-dw-3v': category === 'law' }"
      :data-testid="`results-${category}`"
    >
      <li v-for="(result, index) in results" :key="result.id">
        <LawResultCard v-if="result.type === 'law'" :result="result" />
        <ArticleResultCard
          v-else-if="result.type === 'article'"
          :result="result"
          :position="resultPosition(index)"
        />
        <AmendmentResultCard
          v-else
          :result="result"
          :position="resultPosition(index)"
        />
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
