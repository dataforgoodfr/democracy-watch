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
        'rounded-t-dw-md dw-border-defaut': position === 'first',
        '-mt-px dw-border-defaut': position === 'middle',
        '-mt-px rounded-b-dw-md dw-border-defaut': position === 'last'
      }
    ]"
  >
    <slot />
  </div>
</template>
