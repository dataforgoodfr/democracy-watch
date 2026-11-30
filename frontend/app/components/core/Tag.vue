<script setup lang="ts">
  withDefaults(
    defineProps<{ state?: 'default' | 'selected' | 'removable' }>(),
    { state: 'default' }
  )

  const emit = defineEmits<{ remove: [] }>()
</script>

<template>
  <span
    class="dw-tag"
    :class="{
      'dw-tag--selected': state === 'selected',
      'dw-tag--removable': state === 'removable'
    }"
  >
    <UIcon
      v-if="state === 'selected'"
      name="i-lucide-check"
      aria-hidden="true"
      class="size-3.5"
    />
    <slot />
    <button
      v-if="state === 'removable'"
      type="button"
      class="inline-flex size-4 cursor-pointer items-center justify-center rounded-full hover:bg-(--dw-fond-selection) focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-dw-focus) active:bg-(--dw-fond-selection)"
      aria-label="Supprimer ce tag"
      @click="emit('remove')"
    >
      <UIcon name="i-lucide-x" aria-hidden="true" class="size-3" />
    </button>
  </span>
</template>
