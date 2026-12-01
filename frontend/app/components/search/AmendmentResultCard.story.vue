<script setup lang="ts">
  import AmendmentResultCard from '@/components/search/AmendmentResultCard.vue'
  import type { AmendmentSearchResult } from '@/types/search'

  const result: AmendmentSearchResult = {
    id: 'amendement-123',
    type: 'amendment',
    number: '123',
    group: 'Écologiste',
    authors: 'Mme Exemple',
    parties: 'Déposé en commission',
    lawTitle: 'Projet de loi relatif à la transition énergétique',
    articleReference: 'Article 4',
    status: 'Adopté',
    excerpt: [
      { text: 'Renforcer les mesures de ' },
      { text: 'rénovation énergétique', highlighted: true },
      { text: ' des bâtiments.' }
    ],
    duplicateLabel: 'Identique à l’amendement 98',
    commission: 'Commission du développement durable',
    opinions: 'Avis favorable',
    summary: 'Résumé généré automatiquement'
  }
</script>

<template>
  <Story title="Search/AmendmentResultCard">
    <Variant title="Complet">
      <div class="p-dw-4v">
        <AmendmentResultCard :result="result" />
      </div>
    </Variant>
    <Variant title="Sans informations complémentaires">
      <div class="p-dw-4v">
        <AmendmentResultCard
          :result="{
            ...result,
            parties: undefined,
            duplicateLabel: undefined,
            commission: undefined,
            opinions: undefined
          }"
        />
      </div>
    </Variant>
    <Variant title="Rejeté">
      <div class="p-dw-4v">
        <AmendmentResultCard :result="{ ...result, status: 'Rejeté' }" />
      </div>
    </Variant>
  </Story>
</template>
