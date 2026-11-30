<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import SearchResultSection from '@/components/search/SearchResultSection.vue'
  import SearchTypeTabs from '@/components/search/SearchTypeTabs.vue'
  import { searchMock } from '@/composables/useMockSearch'
  import type {
    SearchCategory,
    SearchCounts,
    SearchFilter,
    SearchResponse,
    SearchResult
  } from '@/types/search'

  const route = useRoute()
  const query = useSearchQuery()
  const selectedFilter = computed<SearchFilter>(() => {
    const type = route.query.type
    if (
      type === 'all' ||
      type === 'law' ||
      type === 'article' ||
      type === 'amendment'
    ) {
      return type
    }
    return 'all'
  })

  const sections: { category: SearchCategory; title: string }[] = [
    { category: 'law', title: 'Textes de loi' },
    { category: 'article', title: 'Articles' },
    { category: 'amendment', title: 'Amendements' }
  ]
  const emptyCounts: SearchCounts = { law: 0, article: 0, amendment: 0 }
  const searchResponse = ref<SearchResponse | null>(null)
  const categoryResponse = computed(() =>
    searchResponse.value?.mode === 'category' ? searchResponse.value : null
  )
  const searchError = ref('')
  const pageError = ref('')
  const loading = ref(false)
  const loadingMore = ref(false)
  const visibleResults = ref<SearchResult[]>([])
  const nextOffset = ref(0)
  const hasMore = ref(false)
  const requestId = ref(0)

  const total = computed(() => searchResponse.value?.total ?? 0)
  const counts = computed(() => searchResponse.value?.counts ?? emptyCounts)
  const formattedTotal = computed(() =>
    new Intl.NumberFormat('fr-FR').format(total.value)
  )
  const activeCategory = computed(() =>
    selectedFilter.value === 'all' ? 'law' : selectedFilter.value
  )

  useHead({
    title: computed(() =>
      query.value ? `Recherche : ${query.value}` : 'Recherche'
    )
  })

  async function loadSearch() {
    const currentRequestId = ++requestId.value
    searchResponse.value = null
    searchError.value = ''
    pageError.value = ''
    visibleResults.value = []
    nextOffset.value = 0
    hasMore.value = false
    loadingMore.value = false
    loading.value = true

    try {
      const response = await searchMock(query.value, selectedFilter.value)
      if (currentRequestId !== requestId.value) return

      searchResponse.value = response
      if (response.mode === 'category') {
        visibleResults.value = response.items
        nextOffset.value = response.items.length
        hasMore.value = response.hasMore
      }
    } catch (error) {
      if (currentRequestId !== requestId.value) return
      searchError.value =
        error instanceof Error
          ? error.message
          : "La recherche n'a pas pu aboutir."
    } finally {
      if (currentRequestId === requestId.value) loading.value = false
    }
  }

  async function loadMore() {
    const category = selectedFilter.value
    if (
      category === 'all' ||
      !hasMore.value ||
      loadingMore.value ||
      searchResponse.value?.mode !== 'category'
    ) {
      return
    }

    const currentRequestId = requestId.value
    loadingMore.value = true
    pageError.value = ''

    try {
      const response = await searchMock(query.value, category, nextOffset.value)
      if (currentRequestId !== requestId.value) return
      if (response.mode !== 'category') return

      const existingIds = new Set(visibleResults.value.map(result => result.id))
      const newResults = response.items.filter(
        result => !existingIds.has(result.id)
      )
      visibleResults.value = [...visibleResults.value, ...newResults]
      nextOffset.value = response.offset + response.items.length
      hasMore.value = response.hasMore
    } catch {
      if (currentRequestId === requestId.value) {
        pageError.value = "La suite des résultats n'a pas pu être chargée."
      }
    } finally {
      if (currentRequestId === requestId.value) loadingMore.value = false
    }
  }

  watch([query, selectedFilter], () => void loadSearch(), { immediate: true })
</script>

<template>
  <section class="flex flex-col gap-dw-6v" :aria-busy="loading">
    <header class="flex flex-col gap-1.5">
      <h1
        class="text-3xl leading-10 font-bold text-(--dw-texte-titre)"
        data-testid="search-title"
      >
        <template v-if="query && searchResponse">
          {{ formattedTotal }}
          {{ total === 1 ? 'résultat' : 'résultats' }} pour «
          <span data-testid="search-query">{{ query }}</span> »
        </template>
        <template v-else-if="query">
          Recherche pour « <span data-testid="search-query">{{ query }}</span> »
        </template>
        <template v-else>
          Recherche
          <span class="sr-only" data-testid="search-query"></span>
        </template>
      </h1>
      <p class="dw-text-sm text-(--dw-texte-mention)">
        Dans les textes de loi, leurs articles et les amendements déposés -
        Assemblée nationale
      </p>
    </header>

    <div
      v-if="loading"
      role="status"
      aria-live="polite"
      class="flex flex-col gap-4"
      data-testid="search-loading"
    >
      <span class="sr-only">Recherche en cours...</span>
      <USkeleton class="h-8 w-full max-w-80" />
      <USkeleton class="h-32 w-full" />
    </div>

    <div
      v-else-if="searchError"
      role="alert"
      class="flex flex-col items-start gap-3 rounded-dw-md border border-(--dw-statut-erreur) bg-(--dw-statut-erreur-fond) p-dw-6v"
      data-testid="search-error"
    >
      <p class="font-bold text-(--dw-statut-erreur)">{{ searchError }}</p>
      <button
        type="button"
        class="dw-btn dw-btn--secondaire"
        data-testid="search-retry"
        @click="loadSearch"
      >
        Réessayer
      </button>
    </div>

    <template v-else-if="searchResponse">
      <SearchTypeTabs
        :query="query"
        :selected="selectedFilter"
        :total="total"
        :counts="counts"
      />

      <p
        v-if="searchResponse.total === 0"
        role="status"
        class="rounded-dw-md border border-(--dw-bordure-defaut) bg-(--dw-fond-surface) p-dw-6v text-(--dw-texte-defaut)"
        data-testid="search-no-results"
      >
        {{
          query
            ? `Aucun résultat trouvé pour « ${query} ».`
            : 'Aucun mot-clé recherché.'
        }}
      </p>

      <template v-else-if="searchResponse.mode === 'all'">
        <SearchResultSection
          v-for="section in sections"
          :key="section.category"
          :category="section.category"
          :title="section.title"
          :query="query"
          :count="searchResponse.counts[section.category]"
          :results="searchResponse.sections[section.category]"
        />
      </template>

      <template v-else-if="categoryResponse">
        <SearchResultSection
          :category="activeCategory"
          :title="
            sections.find(section => section.category === activeCategory)
              ?.title ?? ''
          "
          :query="query"
          :count="counts[activeCategory]"
          :results="visibleResults"
          :show-view-all="false"
          :has-more="hasMore"
          :loading-more="loadingMore"
          @load-more="loadMore"
        />
        <div
          v-if="pageError"
          role="alert"
          class="flex flex-wrap items-center justify-between gap-3 rounded-dw-md border border-(--dw-statut-erreur) bg-(--dw-statut-erreur-fond) p-dw-4v"
          data-testid="search-page-error"
        >
          <p class="text-(--dw-statut-erreur)">{{ pageError }}</p>
          <button
            type="button"
            class="dw-btn dw-btn--secondaire"
            @click="loadMore"
          >
            Réessayer
          </button>
        </div>
      </template>
    </template>
  </section>
</template>
