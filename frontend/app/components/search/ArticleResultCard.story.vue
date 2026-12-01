<script setup lang="ts">
  import ArticleResultCard from '@/components/search/ArticleResultCard.vue'
  import type { ArticleSearchResult } from '@/types/search'

  const result: ArticleSearchResult = {
    id: 'article-4',
    type: 'article',
    number: 'Article 4',
    title: 'Rénovation des bâtiments publics',
    lawTitle: 'Projet de loi relatif à la transition énergétique',
    excerpt: [
      { text: 'Les collectivités mettent en œuvre un programme de ' },
      { text: 'rénovation énergétique', highlighted: true },
      { text: ' de leurs bâtiments.' }
    ],
    status: 'Adopté en commission',
    summary: 'Précise les objectifs de rénovation.',
    amendmentCount: 18,
    upcomingCount: 3
  }
</script>

<template>
  <Story title="Search/ArticleResultCard">
    <Variant title="Avec amendements et statut">
      <div class="p-dw-4v">
        <ArticleResultCard :result="result" />
      </div>
    </Variant>
    <Variant title="Sans informations complémentaires">
      <div class="p-dw-4v">
        <ArticleResultCard
          :result="{
            ...result,
            status: undefined,
            summary: undefined,
            amendmentCount: undefined,
            upcomingCount: undefined
          }"
        />
      </div>
    </Variant>
  </Story>
</template>
