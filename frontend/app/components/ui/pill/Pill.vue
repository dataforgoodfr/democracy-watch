<script setup lang="ts">
  import { Badge } from '@/components/ui/badge'

  defineOptions({ inheritAttrs: false })

  const selected = defineModel<boolean>('selected', { default: false })
</script>

<template>
  <Badge
    v-bind="$attrs"
    as="button"
    type="button"
    variant="outline"
    color="neutral"
    :aria-pressed="selected"
    :data-selected="selected"
    :class="[
      'h-10 rounded-full px-4 text-base font-normal normal-case antialiased',
      'gap-2 transition-colors',
      'disabled:cursor-not-allowed disabled:opacity-50',
      selected
        ? 'border-transparent bg-neutral-900 text-neutral-50 hover:bg-neutral-500 active:bg-neutral-500'
        : 'border-neutral-200 bg-white text-neutral-950 hover:border-neutral-400 hover:bg-neutral-100'
    ]"
    @click="selected = !selected"
  >
    <slot />
    <span
      v-if="selected"
      class="inline-flex size-3 items-center justify-center"
    >
      <Icon name="lucide:check" aria-hidden="true" />
    </span>
  </Badge>
</template>
