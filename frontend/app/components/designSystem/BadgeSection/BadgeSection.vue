<template>
  <DesignSystemSection>
    <template #title>
      Badge de statut - <span class="text-blue-600"><a href="https://ui.nuxt.com/docs/components/badge" target="_blank">NUXT UI - Badge</a></span>
    </template>

    <template #subtitle>
      Statut d'un amendement ou d'un texte. Toujours un libellé texte : la couleur seule ne suffit pas.
    </template>

    <template #content>
      <div class="flex flex-wrap items-center gap-3">
        <UBadge color="success">Adopté</UBadge>
        <UBadge color="error">Rejeté</UBadge>
        <UBadge color="error">Art.3 menacé</UBadge>
        <UBadge color="neutral">En attente</UBadge>
        <UBadge color="secondary">12 Nouveaux</UBadge>
        <UBadge color="info">Commission au fond</UBadge>
        <UBadge color="warning">Commission au fond - j-1</UBadge>
        <UBadge>Label</UBadge>
      </div>
    </template>
  </DesignSystemSection>
</template>
