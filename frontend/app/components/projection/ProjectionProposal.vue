<script setup lang="ts">
  import type { Change, ProjectionAmendment } from '~/types/projection'

  defineProps<{ amendment: ProjectionAmendment; change: Change }>()
</script>

<template>
  <div
    class="flex flex-col gap-dw-2v rounded-dw-sm border border-dw-fond-marque-accent bg-dw-fond-marque px-dw-4v py-dw-3v"
    data-testid="proposal"
  >
    <div
      class="flex flex-wrap items-center gap-dw-2v text-xs font-bold tracking-wide text-dw-texte-titre uppercase"
    >
      <span>N°{{ amendment.number }}</span>
      <span v-if="amendment.author" class="min-w-0"
        >- {{ amendment.author }}</span
      >
      <ProjectionStatus :status="amendment.status" />
      <span class="ml-auto text-dw-texte-mention">{{
        changePlace(change)
      }}</span>
    </div>
    <p class="font-loi leading-relaxed">
      <ProjectionDiff :segments="change.segments" />
    </p>
  </div>
</template>
