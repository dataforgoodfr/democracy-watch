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
      'h-dw-10v rounded-dw-pilule px-dw-4v dw-text-lg font-normal normal-case dw-border-defaut',
      'gap-dw-2v transition-colors focus-visible:ring-dw-focus/50',
      'disabled:cursor-not-allowed disabled:opacity-50',
      selected
        ? 'border-transparent bg-dw-fond-action text-dw-texte-inverse hover:bg-dw-fond-action-survol active:bg-dw-fond-action-survol'
        : 'border-dw-bordure-defaut bg-transparent text-dw-texte-titre hover:border-dw-bordure-forte hover:bg-dw-fond-neutre'
    ]"
    @click="selected = !selected"
  >
    <slot />
    <span
      v-if="selected"
      class="inline-flex size-dw-2v items-center justify-center"
    >
      <Icon name="lucide:check" class="size-dw-2v" aria-hidden="true" />
    </span>
  </Badge>
</template>
