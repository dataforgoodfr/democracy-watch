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
      'h-10 rounded-full border px-[18px] py-0 text-base leading-6 font-normal normal-case',
      'gap-1.5 transition-colors focus-visible:ring-3 focus-visible:ring-ring/50',
      'disabled:cursor-not-allowed disabled:opacity-50',
      selected
        ? 'border-transparent bg-neutral-900 text-neutral-50 hover:bg-neutral-500 active:bg-neutral-500'
        : 'border-neutral-200 bg-transparent text-neutral-950 hover:border-neutral-400 hover:bg-neutral-100'
    ]"
    @click="selected = !selected"
  >
    <slot />
    <span
      v-if="selected"
      class="inline-flex size-2.5 items-center justify-center"
    >
      <Icon name="lucide:check" class="size-2.5" aria-hidden="true" />
    </span>
  </Badge>
</template>
