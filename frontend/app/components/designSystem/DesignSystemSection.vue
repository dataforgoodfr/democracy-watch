<script lang="ts" setup>
defineSlots<{
  title(): any
  subtitle?(): any
  content(): any
}>()
</script>

<template>
  <section class="w-full max-w-360 not-last:mb-6">
    <h5 class="mb-3 text-left font-bold">
      <slot name="title" />
    </h5>
    <p v-if="$slots.subtitle" class="text-sm text-gray-600 text-left mb-3">
      <slot name="subtitle" />
    </p>
    <div class="frounded-xl border border-dashed border-violet-400 rounded-lg p-4">
      <slot name="content" />
    </div>
  </section>
</template>
