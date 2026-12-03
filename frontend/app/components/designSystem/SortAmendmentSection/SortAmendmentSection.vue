<script lang="ts" setup>
  import type { BadgeVariants } from '@/components/ui/badge/index'
  import Badge from '@/components/ui/badge/Badge.vue'
  type BadgeType = {
    color: BadgeVariants['color']
    icon: string
    label: string
  }
  const badges: BadgeType[] = [
    { color: 'neutral', icon: 'i-lucide-clock', label: 'En attente' },
    { color: 'info', icon: 'i-lucide-messages-square', label: 'En discussion' },
    { color: 'success', icon: 'i-lucide-check', label: 'Adopté' },
    { color: 'error', icon: 'i-lucide-x', label: 'Rejeté' },
    { color: 'warning', icon: 'i-lucide-ban', label: 'Irrecevable' },
    { color: 'neutral', icon: 'i-lucide-user-x', label: 'Non soutenu' }
  ]
</script>
<template>
  <DesignSystemSection>
    <template #title> Sort d’amendement · Democracy Watch </template>

    <template #subtitle>
      Où en est l’amendement. 4 familles lisibles d’un coup d’œil : en cours,
      adopté / rejeté, bloqué en amont, caduc. Icône + libellé : la couleur
      seule ne suffit pas.
    </template>

    <template #content>
      <div class="flex flex-wrap items-center gap-3">
        <div
          v-for="(badge, index) in badges"
          :key="`badge-${index}`"
          class="flex flex-col items-start"
        >
          <Badge :color="badge.color" :icon="badge.icon" class="mb-2">
            {{ badge.label }}
          </Badge>
          <Badge size="lg" :color="badge.color" :icon="badge.icon">{{
            badge.label
          }}</Badge>
        </div>
      </div>
    </template>
  </DesignSystemSection>
</template>
