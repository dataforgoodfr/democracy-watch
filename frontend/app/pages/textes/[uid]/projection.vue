<script setup lang="ts">
  import { Search, X } from '@lucide/vue'
  import { Badge } from '@/components/ui/badge'
  import { Button } from '@/components/ui/button'
  import {
    InputGroup,
    InputGroupAddon,
    InputGroupInput
  } from '@/components/ui/input-group'
  import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue
  } from '@/components/ui/select'

  const route = useRoute()
  const textUid = computed(() => String(route.params.uid))
  const { data: algorithms } = useAlgorithms()
  const algorithm = computed(() => {
    const asked = route.query.algorithme
    const names = algorithms.value?.names
    return typeof asked === 'string' && (!names || names.includes(asked))
      ? asked
      : 'engine'
  })

  const { data: projection, status, error } = useProjection(textUid, algorithm)
  const algorithmNames = computed(
    () => algorithms.value?.names ?? [algorithm.value]
  )

  const selectedUid = ref<string | null>(null)
  const alineaFilter = ref<string | null>(null)
  const search = ref('')

  const selected = computed(
    () =>
      projection.value?.amendments.find(a => a.uid === selectedUid.value) ??
      null
  )
  const counts = computed(() =>
    countByAlinea(projection.value?.amendments ?? [])
  )
  const amendments = computed(() => {
    const filter = alineaFilter.value
    return (projection.value?.amendments ?? []).filter(
      a =>
        (!filter || touchedAlineas(a).has(filter)) &&
        matchesSearch(a, search.value)
    )
  })
  const filtered = computed(() => !!alineaFilter.value || !!search.value)

  useHead({
    title: computed(() => projection.value?.title ?? 'Projection')
  })

  function reset() {
    alineaFilter.value = null
    search.value = ''
  }

  async function changeAlgorithm(name: unknown) {
    if (typeof name !== 'string') return
    await navigateTo({ query: { ...route.query, algorithme: name } })
  }

  const textPanel = useTemplateRef<HTMLElement>('textPanel')

  function select(uid: string) {
    selectedUid.value = uid
    textPanel.value?.scrollTo({ top: 0 })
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
      <header class="flex flex-col gap-dw-3v">
        <div class="flex flex-wrap gap-dw-2v">
          <Badge variant="secondary" class="rounded-dw-sm">
            {{ textType(projection.text_uid) }}
          </Badge>
          <Badge
            v-if="textNumber(projection.text_uid)"
            variant="outline"
            class="rounded-dw-sm"
          >
            N° {{ textNumber(projection.text_uid) }}
          </Badge>
        </div>
        <h1
          class="line-clamp-2 text-2xl font-bold text-dw-texte-titre"
          :title="projection.title"
        >
          {{ projection.title }}
        </h1>
      </header>

      <div
        class="grid gap-dw-6v md:h-[calc(100dvh-18rem)] md:min-h-96 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]"
      >
        <div
          class="flex min-h-0 flex-col overflow-hidden rounded-dw-md border border-dw-bordure-defaut bg-dw-fond-surface"
        >
          <div
            class="flex flex-col gap-dw-3v border-b border-dw-bordure-defaut p-dw-4v"
          >
            <InputGroup class="bg-dw-fond-surface">
              <InputGroupInput
                v-model="search"
                placeholder="Rechercher par numéro, auteur, article"
                aria-label="Rechercher un amendement"
                data-testid="amendment-search"
              />
              <InputGroupAddon>
                <Search />
              </InputGroupAddon>
            </InputGroup>
            <div v-if="alineaFilter" class="flex">
              <Badge
                variant="secondary"
                class="h-auto gap-dw-1v rounded-dw-pilule py-0 pr-0"
                data-testid="alinea-filter"
              >
                {{ alineaLabel(alineaFilter) }}
                <Button
                  variant="ghost"
                  size="icon-xs"
                  class="rounded-dw-pilule"
                  aria-label="Retirer le filtre sur l'alinéa"
                  @click="alineaFilter = null"
                >
                  <X aria-hidden="true" />
                </Button>
              </Badge>
            </div>
            <div class="flex items-center gap-dw-2v">
              <h2 class="font-bold text-dw-texte-titre" data-testid="count">
                {{ plural(amendments.length, 'amendement') }}
              </h2>
              <Button
                v-if="filtered"
                variant="link"
                size="xs"
                class="ml-auto"
                @click="reset"
              >
                Réinitialiser
              </Button>
            </div>
          </div>
          <ul
            class="min-h-0 flex-1 divide-y divide-dw-bordure-defaut overflow-y-auto"
            data-testid="amendment-list"
          >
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
          class="flex min-h-0 flex-col overflow-hidden rounded-dw-md border border-dw-bordure-defaut bg-dw-fond-surface"
        >
          <div
            class="flex items-center gap-dw-3v border-b border-dw-bordure-defaut px-dw-6v py-dw-3v"
          >
            <h2 class="font-bold text-dw-texte-titre">
              {{
                selected
                  ? `Projection de l'amendement n°${selected.number}`
                  : 'Projection'
              }}
            </h2>
            <Select
              :model-value="algorithm"
              @update:model-value="changeAlgorithm"
            >
              <SelectTrigger
                size="sm"
                class="ml-auto rounded-dw-pilule"
                aria-label="Algorithme de projection"
                data-testid="algorithm"
              >
                <span class="text-dw-texte-mention">Algorithme :</span>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem
                  v-for="name in algorithmNames"
                  :key="name"
                  :value="name"
                >
                  {{ name }}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div
            ref="textPanel"
            class="min-h-0 flex-1 overflow-y-auto p-dw-6v"
            data-testid="text-panel"
          >
            <p v-if="!selected" class="text-dw-texte-mention">
              Sélectionnez un amendement pour voir sa projection.
            </p>
            <div
              v-else-if="!selected.changes.length"
              class="flex flex-col gap-dw-2v text-dw-texte-mention"
              data-testid="not-projected"
            >
              <p>
                L'algorithme {{ projection.algorithm }} n'a pas su projeter
                l'amendement n°{{ selected.number
                }}<template v-if="selected.reason">
                  : {{ reasonLabel(selected.reason) }}</template
                >.
              </p>
              <p v-if="selected.instruction">
                Instruction non appliquée : « {{ selected.instruction }} »
              </p>
            </div>
            <ProjectionText
              v-else
              :articles="projection.articles"
              :amendments="projection.amendments"
              :selected="selected"
              :counts="counts"
              @filter="alineaFilter = $event"
            />
          </div>
        </div>
      </div>
    </template>
  </section>
</template>
