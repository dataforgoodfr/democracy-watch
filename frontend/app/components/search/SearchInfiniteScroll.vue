<script setup lang="ts">
  import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

  const props = defineProps<{
    hasMore: boolean
    loading?: boolean
  }>()

  const emit = defineEmits<{ 'load-more': [] }>()

  const sentinel = ref<HTMLElement | null>(null)
  const requestPending = ref(false)
  let observer: IntersectionObserver | undefined

  watch(
    () => props.loading,
    (loading, wasLoading) => {
      if (wasLoading && !loading) requestPending.value = false
    }
  )

  onMounted(() => {
    if (!sentinel.value || typeof IntersectionObserver === 'undefined') return

    observer = new IntersectionObserver(
      entries => {
        const isVisible = entries.some(entry => entry.isIntersecting)
        if (
          !isVisible ||
          !props.hasMore ||
          props.loading ||
          requestPending.value
        ) {
          return
        }

        requestPending.value = true
        emit('load-more')
      },
      { rootMargin: '200px' }
    )

    observer.observe(sentinel.value)
  })

  onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div
    v-if="hasMore"
    ref="sentinel"
    role="status"
    aria-live="polite"
    class="py-4 text-center text-(--dw-texte-mention)"
    data-testid="search-infinite-scroll"
  >
    <span v-if="loading">Chargement des résultats...</span>
    <span v-else class="sr-only"
      >Les résultats suivants seront chargés automatiquement.</span
    >
  </div>
</template>
