<script setup lang="ts">
  import { ArrowRight } from '@lucide/vue'
  import { Badge } from '@/components/ui/badge'
  import { Button } from '@/components/ui/button'
  import type {
    Change,
    ProjectionAmendment,
    ProjectionArticle
  } from '~/types/projection'

  const props = defineProps<{
    articles: ProjectionArticle[]
    amendments: ProjectionAmendment[]
    selected: ProjectionAmendment
    counts: Map<string, number>
  }>()
  defineEmits<{ filter: [alineaId: string]; select: [uid: string] }>()

  const changed = computed(
    () =>
      new Map(
        props.selected.changes
          .filter(c => c.alinea_id !== null)
          .map(c => [c.alinea_id, c])
      )
  )

  const inserted = computed(() => {
    const byKey = new Map<string, Change[]>()
    for (const change of props.selected.changes) {
      if (change.alinea_id !== null || change.article === null) continue
      const key = insertionKey(change)
      byKey.set(key, [...(byKey.get(key) ?? []), change])
    }
    return byKey
  })

  const touched = computed(() =>
    props.articles.filter(article =>
      props.selected.changes.some(c => c.article === article.number)
    )
  )

  const newArticles = computed(() =>
    props.selected.changes.filter(c => c.article === null)
  )

  const byArticle = computed(() => {
    const counts = new Map<string, number>()
    for (const amendment of props.amendments) {
      const number = targetedArticle(amendment.article)
      if (number) counts.set(number, (counts.get(number) ?? 0) + 1)
    }
    return counts
  })

  function lines(article: ProjectionArticle) {
    const focus = touchedAlineas(props.selected)
    const first = article.alineas[0]
    if (first && inserted.value.has(`debut:${article.number}`))
      focus.add(first.id)
    return excerpt(article.alineas, focus)
  }

  function others(alineaId: string): ProjectionAmendment[] {
    return props.amendments.filter(
      a => a.uid !== props.selected.uid && touchedAlineas(a).has(alineaId)
    )
  }
</script>

<template>
  <div class="flex flex-col gap-dw-10v">
    <article
      v-for="article in touched"
      :id="articleAnchor(article.number)"
      :key="article.number"
      class="flex flex-col gap-dw-4v"
    >
      <div class="flex items-center gap-dw-3v">
        <h2 class="text-xl font-bold text-dw-texte-titre">
          Article {{ article.number }}
        </h2>
        <Badge
          v-if="byArticle.get(article.number)"
          variant="outline"
          class="rounded-dw-sm text-[0.6875rem] font-bold tracking-wide uppercase"
        >
          {{ plural(byArticle.get(article.number) ?? 0, 'amendement') }}
        </Badge>
      </div>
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

      <ProjectionProposal
        v-for="(change, rank) in inserted.get(`debut:${article.number}`) ?? []"
        :key="rank"
        :amendment="selected"
        :change="change"
      />

      <template
        v-for="line in lines(article)"
        :key="line.kind === 'gap' ? `gap-${line.after}` : line.alinea.id"
      >
        <p
          v-if="line.kind === 'gap'"
          class="pl-15 text-sm text-dw-texte-mention italic"
          data-testid="gap"
        >
          {{
            line.count > 1
              ? `${line.count} alinéas inchangés`
              : '1 alinéa inchangé'
          }}
        </p>
        <template v-else>
          <div
            :id="line.alinea.id"
            data-testid="alinea"
            class="flex items-start gap-dw-3v"
            :class="
              changed.has(line.alinea.id)
                ? '-mx-dw-3v border-l-4 border-dw-bordure-action bg-dw-fond-selection p-dw-3v'
                : ''
            "
          >
            <span
              class="mt-0.5 w-12 shrink-0 rounded-dw-pilule px-dw-2v text-center text-xs font-bold"
              :class="
                changed.has(line.alinea.id)
                  ? 'bg-dw-fond-action text-dw-texte-inverse'
                  : 'bg-dw-fond-neutre text-dw-texte-mention'
              "
              :aria-label="`alinéa ${line.rank}`"
              >al. {{ line.rank }}</span
            >
            <div class="flex min-w-0 flex-1 flex-col gap-dw-3v">
              <p
                v-if="!changed.has(line.alinea.id)"
                class="line-clamp-2 font-loi leading-relaxed text-dw-texte-mention"
              >
                {{ line.alinea.text }}
              </p>
              <template v-else>
                <ProjectionProposal
                  :amendment="selected"
                  :change="changed.get(line.alinea.id)!"
                />
                <div v-if="others(line.alinea.id).length" class="flex flex-col">
                  <p
                    class="text-xs font-bold tracking-wide text-dw-texte-mention uppercase"
                  >
                    Autres amendements sur l'alinéa {{ line.rank }}
                  </p>
                  <ul class="flex flex-col">
                    <li
                      v-for="other in others(line.alinea.id)"
                      :key="other.uid"
                    >
                      <Button
                        variant="link"
                        size="xs"
                        class="max-w-full px-0"
                        data-testid="other-amendment"
                        @click="$emit('select', other.uid)"
                      >
                        <span class="truncate">
                          n°{{ other.number }}
                          <template v-if="other.author">
                            - {{ other.author }}</template
                          >
                        </span>
                      </Button>
                    </li>
                  </ul>
                </div>
              </template>
            </div>
            <Button
              v-if="counts.get(line.alinea.id)"
              variant="outline"
              size="xs"
              class="rounded-dw-pilule"
              :aria-label="`Filtrer les amendements de l'alinéa ${line.rank}`"
              @click="$emit('filter', line.alinea.id)"
            >
              {{ plural(counts.get(line.alinea.id) ?? 0, 'amdt') }}
              <ArrowRight data-icon="inline-end" aria-hidden="true" />
            </Button>
          </div>
          <div
            v-for="(change, rank) in inserted.get(line.alinea.id) ?? []"
            :key="rank"
            class="ml-15"
            data-testid="inserted"
          >
            <ProjectionProposal :amendment="selected" :change="change" />
          </div>
        </template>
      </template>
    </article>

    <section
      v-if="newArticles.length"
      :id="NEW_ARTICLES_ANCHOR"
      class="flex flex-col gap-dw-4v"
    >
      <h2 class="text-xl font-bold text-dw-texte-titre">
        Article additionnel proposé
      </h2>
      <ProjectionProposal
        v-for="(change, rank) in newArticles"
        :key="rank"
        :amendment="selected"
        :change="change"
      />
    </section>
  </div>
</template>
