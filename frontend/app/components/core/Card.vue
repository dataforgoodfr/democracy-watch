<script setup lang="ts">
  withDefaults(
    defineProps<{
      position?: 'first' | 'middle' | 'last' | 'single'
    }>(),
    { position: 'single' }
  )
</script>

<template>
  <div
    :class="[
      'bg-(--dw-fond-surface)',
      {
        'rounded-dw-md dw-border-defaut': position === 'single',
        'rounded-t-dw-md border-b-0 dw-border-defaut': position === 'first',
        'border-x border-(--dw-bordure-defaut)': position === 'middle',
        'rounded-b-dw-md border-t-0 dw-border-defaut': position === 'last'
      }
    ]"
  >
    <slot />
  </div>
</template>
