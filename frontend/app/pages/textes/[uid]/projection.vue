<script setup lang="ts">
  import { Button } from '@/components/ui/button'

  const route = useRoute()
  const textUid = computed(() => String(route.params.uid))
  const algorithm = computed(() =>
    typeof route.query.algorithme === 'string'
      ? route.query.algorithme
      : 'engine'
  )

  const { data: projection, status, error } = useProjection(textUid, algorithm)

  const selectedUid = ref<string | null>(null)
  const alineaFilter = ref<string | null>(null)

  const selected = computed(
    () =>
      projection.value?.amendments.find(a => a.uid === selectedUid.value) ??
      null
  )
  const counts = computed(() =>
    countByAlinea(projection.value?.amendments ?? [])
  )
  const amendments = computed(() => {
    const all = projection.value?.amendments ?? []
    const filter = alineaFilter.value
    return filter ? all.filter(a => touchedAlineas(a).has(filter)) : all
  })

  useHead({
    title: computed(() => projection.value?.title ?? 'Projection')
  })

  const textPanel = useTemplateRef<HTMLElement>('textPanel')

  async function select(uid: string) {
    selectedUid.value = uid
    const change = selected.value?.changes[0]
    if (!change) return
    await nextTick()
    textPanel.value
      ?.querySelector(`[id="${changeTarget(change)}"]`)
      ?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }
</script>

<template>
  <section class="flex flex-col gap-dw-6v">
    <p v-if="status === 'pending'" class="text-dw-texte-mention">
      Chargement de la projection...
    </p>
    <p v-else-if="error" class="text-dw-erreur" data-testid="error">
      {{
        error.statusCode === 404
          ? 'Texte introuvable.'
          : 'Impossible de charger la projection.'
      }}
    </p>

    <template v-else-if="projection">
      <header class="flex flex-col gap-dw-2v">
        <h1 class="text-2xl font-bold text-dw-texte-titre">
          {{ projection.title }}
        </h1>
        <p class="text-sm text-dw-texte-mention">
          {{ projection.text_uid }}, projection par l'algorithme
          {{ projection.algorithm }}
        </p>
      </header>

      <div class="grid gap-dw-6v md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div
          class="overflow-hidden rounded-dw-md border border-dw-bordure-defaut bg-dw-fond-surface"
        >
          <div
            class="flex items-center gap-dw-2v border-b border-dw-bordure-defaut px-dw-4v py-dw-3v"
          >
            <h2 class="font-bold text-dw-texte-titre" data-testid="count">
              {{ plural(amendments.length, 'amendement') }}
            </h2>
            <Button
              v-if="alineaFilter"
              variant="link"
              size="xs"
              class="ml-auto"
              @click="alineaFilter = null"
            >
              Réinitialiser
            </Button>
          </div>
          <ul class="divide-y divide-dw-bordure-defaut">
            <li v-for="amendment in amendments" :key="amendment.uid">
              <ProjectionAmendmentItem
                :amendment="amendment"
                :selected="amendment.uid === selectedUid"
                @select="select(amendment.uid)"
              />
            </li>
          </ul>
        </div>

        <div
          ref="textPanel"
          class="max-h-[calc(100vh-var(--spacing-dw-8v))] overflow-y-auto rounded-dw-md border border-dw-bordure-defaut bg-dw-fond-surface p-dw-6v md:sticky md:top-dw-4v"
        >
          <ProjectionText
            :articles="projection.articles"
            :selected="selected"
            :counts="counts"
            @filter="alineaFilter = $event"
          />
        </div>
      </div>
    </template>
  </section>
</template>
