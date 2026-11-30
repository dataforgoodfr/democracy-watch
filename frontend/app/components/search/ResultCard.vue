<script setup lang="ts">
  import Card from '@/components/core/Card.vue'

  defineProps<{
    resultId: string
    position?: 'first' | 'middle' | 'last' | 'single'
  }>()
</script>

<template>
  <article :aria-labelledby="`${resultId}-title`">
    <Card
      :position="position"
      class="flex flex-col gap-4 px-dw-6v py-dw-4v sm:flex-row sm:items-center sm:gap-dw-6v"
    >
      <div class="min-w-0 flex-1">
        <slot />
      </div>
      <aside
        v-if="$slots.details || $slots.action"
        class="flex shrink-0 flex-wrap items-center gap-2 sm:justify-end"
      >
        <slot name="details" />
        <slot name="action" />
      </aside>
    </Card>
  </article>
</template>
