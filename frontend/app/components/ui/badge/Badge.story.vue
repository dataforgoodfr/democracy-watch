<script lang="ts" setup>
  import { Badge, type BadgeVariants } from '@/components/ui/badge'
  type badgeControlValueProps = {
    variant: BadgeVariants['variant']
    color: BadgeVariants['color']
    size: BadgeVariants['size']
    content: string
    icon: string
  }
  const variants: BadgeVariants['variant'][] = ['soft', 'solid', 'outline']
  const sizes: BadgeVariants['size'][] = ['md', 'lg']
  const icons: string[] = [
    '',
    'i-lucide-clock',
    'i-lucide-messages-square',
    'i-lucide-check',
    'i-lucide-x'
  ]
  const colors: BadgeVariants['color'][] = [
    'neutral',
    'error',
    'info',
    'primary',
    'secondary',
    'success',
    'warning'
  ]
  const badgeControlValue = reactive<badgeControlValueProps>({
    variant: 'soft',
    content: 'Hello World',
    color: 'neutral',
    size: 'md',
    icon: ''
  })
</script>
<template>
  <Story title="UI/Badge" :layout="{ type: 'single' }">
    <template #controls>
      <div class="flex flex-col">
        <HstText title="Button label" v-model="badgeControlValue.content" />
        <HstSelect
          title="Badge Variant"
          v-model="badgeControlValue.variant"
          :options="variants"
        />
        <HstSelect
          title="Badge Colors"
          v-model="badgeControlValue.color"
          :options="colors"
        />
        <HstSelect
          title="Badge Size"
          v-model="badgeControlValue.size"
          :options="sizes"
        />
        <HstSelect
          title="Badge Icon"
          v-model="badgeControlValue.icon"
          :options="icons"
        />
      </div>
    </template>
    <Variant title="All">
      <Badge
        :variant="badgeControlValue.variant"
        :color="badgeControlValue.color"
        :size="badgeControlValue.size"
        :icon="badgeControlValue.icon"
      >
        {{ badgeControlValue.content }}
      </Badge>
    </Variant>
  </Story>
</template>
