<script setup lang="ts">
  import { Badge } from '@/components/ui/badge'
  import type { ProjectionAmendment } from '~/types/projection'

  defineProps<{ amendment: ProjectionAmendment; selected: boolean }>()
  defineEmits<{ select: [] }>()
</script>

<template>
  <button
    type="button"
    :aria-pressed="selected"
    data-testid="amendment"
    class="flex w-full flex-col gap-dw-1v border-l-4 px-dw-4v py-dw-3v text-left transition-colors outline-none hover:bg-dw-fond-neutre focus-visible:ring-3 focus-visible:ring-ring/50"
    :class="
      selected
        ? 'border-dw-bordure-action bg-dw-fond-marque'
        : 'border-transparent'
    "
    @click="$emit('select')"
  >
    <span class="flex items-center gap-dw-2v">
      <span class="font-bold text-dw-texte-titre"
        >n°{{ amendment.number }}</span
      >
      <span class="text-sm text-dw-texte-mention">{{ amendment.article }}</span>
      <Badge :variant="statusVariant(amendment.status)" class="ml-auto">
        {{ statusLabel(amendment.status) }}
      </Badge>
    </span>
    <span class="text-sm text-dw-texte-mention">
      <span v-if="amendment.parent_uid">Sous-amendement, </span
      >{{ changeSummary(amendment) }}
    </span>
  </button>
</template>
