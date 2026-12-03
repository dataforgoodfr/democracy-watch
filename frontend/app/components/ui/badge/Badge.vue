<script setup lang="ts">
  import type { PrimitiveProps } from 'reka-ui'
  import type { HTMLAttributes } from 'vue'
  import type { BadgeVariants } from '.'
  import { reactivePick } from '@vueuse/core'
  import { cn } from 'cn'
  import { Primitive } from 'reka-ui'
  import { badgeVariants } from '.'

  const props = defineProps<
    PrimitiveProps & {
      variant?: BadgeVariants['variant']
      color?: BadgeVariants['color']
      size?: BadgeVariants['size']
      class?: HTMLAttributes['class']
      icon?: string
    }
  >()

  const delegatedProps = reactivePick(props, 'as', 'asChild')
</script>

<template>
  <Primitive
    data-slot="badge"
    :data-variant="variant"
    :data-color="color"
    :class="cn(badgeVariants({ variant, color, size }), props.class)"
    v-bind="delegatedProps"
  >
    <Icon v-if="icon" :name="icon" data-icon="inline-start" />
    <slot />
  </Primitive>
</template>
