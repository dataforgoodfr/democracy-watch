<script setup lang="ts">
  import {
    InputGroup,
    InputGroupAddon,
    InputGroupInput,
  } from '@/components/ui/input-group'
  import { Search } from '@lucide/vue'
import { Button } from '@/components/ui/button'

  const routeQuery = useSearchQuery()
  const query = ref(routeQuery.value)
  watch(routeQuery, value => (query.value = value))

  async function submit() {
    const q = query.value.trim()
    if (!q) return
    await navigateTo({ path: '/recherche', query: { q } })
  }
</script>

<template>
  <form
    role="search"
    class="flex w-full min-w-0 items-center gap-3"
    @submit.prevent="submit"
  >
    <InputGroup class="bg-dw-fond-surface dw-border-forte h-12 flex-1 min-w-0">
      <InputGroupInput
        v-model="query"
        placeholder="Rechercher un texte de loi, un amendement, un article"
        aria-label="Rechercher"
        data-testid="search-input"
        class="placeholder:text-dw-gris-50"
      />
      <InputGroupAddon>
        <Search class="text-dw-gris-50" />
      </InputGroupAddon>
    </InputGroup>

    <Button type="submit" class="h-12 shrink-0 font-bold">
      Rechercher
    </Button>
  </form>
</template>
