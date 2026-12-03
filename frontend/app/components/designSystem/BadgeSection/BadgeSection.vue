<script lang="ts" setup>
  import type { BadgeVariants } from '@/components/ui/badge/index'
  import Badge from '@/components/ui/badge/Badge.vue'
  type Badge = {
    color: BadgeVariants['color']
    label: string
  }
  const badges: Badge[] = [
    { color: 'success', label: 'Adopté' },
    { color: 'error', label: 'Rejeté' },
    { color: 'neutral', label: 'En attente' },
    { color: 'secondary', label: '12 Nouveaux' },
    { color: 'info', label: 'Commission au fond' },
    { color: 'warning', label: 'Commission au fond - j-1' }
  ]
</script>
<template>
  <DesignSystemSection>
    <template #title>
      Badge de statut -
      <span class="text-blue-600"
        ><a href="https://ui.nuxt.com/docs/components/badge" target="_blank"
          >NUXT UI - Badge</a
        ></span
      >
    </template>

    <template #subtitle>
      Statut d'un amendement ou d'un texte. Toujours un libellé texte : la
      couleur seule ne suffit pas.
    </template>

    <template #content>
      <div class="flex flex-wrap items-center gap-3">
        <Badge
          v-for="(badge, index) in badges"
          :key="`badge-${index}`"
          :color="badge.color"
        >
          {{ badge.label }}
        </Badge>
      </div>
    </template>
  </DesignSystemSection>
</template>
