<script setup lang="ts">
  import type { AmendmentStatus } from '@/types/search'

  const props = defineProps<{ status: AmendmentStatus }>()

  const presentations: Record<
    AmendmentStatus,
    { badgeClass: string; icon: string }
  > = {
    'En attente': { badgeClass: '', icon: 'i-lucide-clock-3' },
    'En discussion': {
      badgeClass: 'dw-badge--info',
      icon: 'i-lucide-message-circle'
    },
    Adopté: { badgeClass: 'dw-badge--succes', icon: 'i-lucide-check' },
    Rejeté: { badgeClass: 'dw-badge--erreur', icon: 'i-lucide-x' },
    Irrecevable: {
      badgeClass: 'dw-badge--avertissement',
      icon: 'i-lucide-circle-alert'
    },
    Retiré: { badgeClass: '', icon: 'i-lucide-circle-minus' },
    Tombé: { badgeClass: '', icon: 'i-lucide-arrow-down' },
    'Non soutenu': { badgeClass: '', icon: 'i-lucide-user-round-x' }
  }
</script>

<template>
  <span
    :class="[
      'dw-badge px-dw-2v py-0.5',
      presentations[props.status].badgeClass
    ]"
  >
    <UIcon
      :name="presentations[props.status].icon"
      aria-hidden="true"
      class="size-3"
    />
    {{ props.status }}
  </span>
</template>
