<script setup lang="ts">
  defineProps<{ label: string }>()
</script>

<template>
  <button
    type="button"
    class="inline-flex min-h-8 shrink-0 cursor-pointer items-center gap-2 rounded-dw-sm px-dw-3v py-dw-1v text-sm leading-6 font-bold text-(--dw-texte-action) hover:bg-(--dw-fond-selection)"
    :aria-label="`Voir ${label}`"
  >
    Voir
    <UIcon name="i-lucide-arrow-right" aria-hidden="true" class="size-4" />
  </button>
</template>
