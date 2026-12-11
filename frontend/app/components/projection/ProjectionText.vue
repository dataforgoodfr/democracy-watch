<script setup lang="ts">
  import { Button } from '@/components/ui/button'
  import type {
    Change,
    ProjectionAmendment,
    ProjectionArticle
  } from '~/types/projection'

  const props = defineProps<{
    articles: ProjectionArticle[]
    selected: ProjectionAmendment | null
    counts: Map<string, number>
  }>()
  defineEmits<{ filter: [alineaId: string] }>()

  const changed = computed(
    () =>
      new Map(
        (props.selected?.changes ?? [])
          .filter(c => c.alinea_id !== null)
          .map(c => [c.alinea_id, c])
      )
  )

  const inserted = computed(() => {
    const byKey = new Map<string, Change[]>()
    for (const change of props.selected?.changes ?? []) {
      if (change.alinea_id !== null || change.article === null) continue
      const key = insertionKey(change)
      byKey.set(key, [...(byKey.get(key) ?? []), change])
    }
    return byKey
  })

  const newArticles = computed(() =>
    (props.selected?.changes ?? []).filter(c => c.article === null)
  )
</script>

<template>
  <div class="flex flex-col gap-dw-8v">
    <article
      v-for="article in articles"
      :id="articleAnchor(article.number)"
      :key="article.number"
      class="flex flex-col gap-dw-3v"
    >
      <h2 class="text-xl font-bold text-dw-texte-titre">
        Article {{ article.number }}
      </h2>
      <p
        v-if="article.deleted || article.unchanged"
        class="text-sm text-dw-texte-mention"
      >
        {{
          article.deleted
            ? 'Article supprimé'
            : 'Non modifié : texte absent de cette version'
        }}
      </p>

      <p
        v-for="(change, rank) in inserted.get(`debut:${article.number}`) ?? []"
        :key="rank"
        class="rounded-dw-sm bg-dw-fond-marque px-dw-3v py-dw-2v font-loi"
      >
        <ProjectionDiff :segments="change.segments" />
      </p>

      <template v-for="(alinea, index) in article.alineas" :key="alinea.id">
        <div :id="alinea.id" class="flex scroll-mt-dw-8v items-start gap-dw-3v">
          <span
            class="mt-1 w-10 shrink-0 text-xs text-dw-texte-mention"
            :aria-label="`alinéa ${index + 1}`"
            >al. {{ index + 1 }}</span
          >
          <p
            class="flex-1 font-loi leading-relaxed"
            :class="
              changed.has(alinea.id)
                ? 'rounded-dw-sm bg-dw-fond-marque px-dw-3v py-dw-2v'
                : ''
            "
            data-testid="alinea"
          >
            <ProjectionDiff
              v-if="changed.has(alinea.id)"
              :segments="changed.get(alinea.id)!.segments"
            />
            <template v-else>{{ alinea.text }}</template>
          </p>
          <Button
            v-if="counts.get(alinea.id)"
            variant="outline"
            size="xs"
            :aria-label="`Filtrer les amendements de l'alinéa ${index + 1}`"
            @click="$emit('filter', alinea.id)"
          >
            {{ plural(counts.get(alinea.id) ?? 0, 'amdt') }}
          </Button>
        </div>
        <p
          v-for="(change, rank) in inserted.get(alinea.id) ?? []"
          :key="rank"
          class="ml-13 rounded-dw-sm bg-dw-fond-marque px-dw-3v py-dw-2v font-loi"
          data-testid="inserted"
        >
          <ProjectionDiff :segments="change.segments" />
        </p>
      </template>
    </article>

    <section
      v-if="newArticles.length"
      :id="NEW_ARTICLES_ANCHOR"
      class="flex flex-col gap-dw-3v"
    >
      <h2 class="text-xl font-bold text-dw-texte-titre">
        Article additionnel proposé ({{ selected?.article }})
      </h2>
      <p
        v-for="(change, rank) in newArticles"
        :key="rank"
        class="rounded-dw-sm bg-dw-fond-marque px-dw-3v py-dw-2v font-loi"
      >
        <ProjectionDiff :segments="change.segments" />
      </p>
    </section>
  </div>
</template>
