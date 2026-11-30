<script setup lang="ts">
  import Badge from '@/components/core/Badge.vue'
  import type { AmendmentStatus } from '@/types/search'

  const props = defineProps<{ status: AmendmentStatus }>()

  type BadgeVariant = 'default' | 'info' | 'success' | 'error' | 'warning'

  const presentations: Record<
    AmendmentStatus,
    { variant: BadgeVariant; icon: string }
  > = {
    'En attente': { variant: 'default', icon: 'i-lucide-clock-3' },
    'En discussion': { variant: 'info', icon: 'i-lucide-message-circle' },
    Adopté: { variant: 'success', icon: 'i-lucide-check' },
    Rejeté: { variant: 'error', icon: 'i-lucide-x' },
    Irrecevable: { variant: 'warning', icon: 'i-lucide-circle-alert' },
    Retiré: { variant: 'default', icon: 'i-lucide-circle-minus' },
    Tombé: { variant: 'default', icon: 'i-lucide-arrow-down' },
    'Non soutenu': { variant: 'default', icon: 'i-lucide-user-round-x' }
  }
</script>

<template>
  <Badge :variant="presentations[props.status].variant">
    <UIcon
      :name="presentations[props.status].icon"
      aria-hidden="true"
      class="size-3"
    />
    {{ props.status }}
  </Badge>
</template>
