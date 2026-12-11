<script setup lang="ts">
  import type { ProjectionAmendment } from '~/types/projection'

  const props = defineProps<{
    amendment: ProjectionAmendment
    selected: boolean
  }>()
  defineEmits<{ select: [] }>()

  const kind = computed(() => changeKind(props.amendment))
</script>

<template>
  <button
    type="button"
    :aria-pressed="selected"
    data-testid="amendment"
    class="grid w-full grid-cols-[4.5rem_minmax(0,1fr)_auto] gap-x-dw-3v gap-y-dw-1v border-l-4 px-dw-4v py-dw-3v text-left text-sm transition-colors outline-none hover:bg-dw-fond-neutre focus-visible:ring-3 focus-visible:ring-ring/50"
    :class="
      selected
        ? 'border-dw-bordure-action bg-dw-fond-marque hover:bg-dw-fond-marque'
        : 'border-transparent'
    "
    @click="$emit('select')"
  >
    <span class="text-right text-dw-texte-mention"
      >n°{{ amendment.number }}</span
    >
    <span class="truncate font-bold text-dw-texte-titre">
      {{ amendment.author ?? 'Auteur inconnu' }}
    </span>
    <ProjectionStatus :status="amendment.status" class="justify-self-end" />

    <span class="text-right font-bold text-dw-texte-titre">
      {{ articleLabel(amendment.article) }}
    </span>
    <span class="col-span-2 truncate text-dw-texte-mention">
      <span
        v-if="amendment.parent_uid"
        class="mr-dw-1v text-xs font-bold tracking-wide uppercase"
        >Sous-amdt</span
      >
      <span
        v-if="kind"
        class="mr-dw-1v text-xs font-bold tracking-wide uppercase"
        >{{ kind }}</span
      >
      <span :class="kind ? '' : 'italic'">{{ changeSummary(amendment) }}</span>
    </span>
  </button>
</template>
