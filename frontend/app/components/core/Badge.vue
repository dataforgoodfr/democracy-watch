<script setup lang="ts">
  withDefaults(
    defineProps<{
      variant?: 'default' | 'info' | 'success' | 'error' | 'warning' | 'accent'
      size?: 'sm' | 'md'
      pill?: boolean
    }>(),
    { variant: 'default', size: 'sm', pill: false }
  )
</script>

<template>
  <span
    class="dw-badge"
    :class="[
      `dw-badge--${variant}`,
      `dw-badge--${size}`,
      { 'rounded-dw-pilule': pill }
    ]"
  >
    <slot />
  </span>
</template>
