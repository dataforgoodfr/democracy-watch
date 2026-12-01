<script setup lang="ts">
  import LawResultCard from '@/components/search/LawResultCard.vue'
  import type { LawSearchResult } from '@/types/search'

  const result: LawSearchResult = {
    id: 'loi-transition-energetique',
    type: 'law',
    kind: 'Projet de loi',
    commission: 'Commission du développement durable',
    title: 'Projet de loi relatif à la transition énergétique',
    excerpt: [
      { text: 'Le texte définit les objectifs de ' },
      { text: 'transition énergétique', highlighted: true },
      { text: ' pour les prochaines années.' }
    ],
    metadata: 'Déposé le 12 mars 2026'
  }
</script>

<template>
  <Story title="Search/LawResultCard">
    <Variant title="Avec commission et métadonnées">
      <div class="p-dw-4v">
        <LawResultCard :result="result" />
      </div>
    </Variant>
    <Variant title="Sans informations complémentaires">
      <div class="p-dw-4v">
        <LawResultCard
          :result="{ ...result, commission: undefined, metadata: undefined }"
        />
      </div>
    </Variant>
  </Story>
</template>
