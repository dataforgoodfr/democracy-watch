<script setup lang="ts">
  import ResultCard from '@/components/search/ResultCard.vue'
</script>

<template>
  <Story title="Search/ResultCard">
    <Variant title="Avec zone de détails">
      <div class="p-dw-4v">
        <ResultCard result-id="resultat-1">
          <div class="flex flex-col gap-1">
            <h3 id="resultat-1-title" class="font-bold">Titre du résultat</h3>
            <p>Résumé du résultat de recherche.</p>
          </div>
          <template #details>
            <CoreBadge variant="warning" pill>3 à venir</CoreBadge>
          </template>
        </ResultCard>
      </div>
    </Variant>
    <Variant title="Sans zone de détails">
      <div class="p-dw-4v">
        <ResultCard result-id="resultat-2">
          <div class="flex flex-col gap-1">
            <h3 id="resultat-2-title" class="font-bold">Titre du résultat</h3>
            <p>Résumé du résultat de recherche.</p>
          </div>
        </ResultCard>
      </div>
    </Variant>
    <Variant title="Différentes positions">
      <div class="p-dw-4v">
        <ResultCard result-id="resultat-first" position="first">
          <h3 id="resultat-first-title" class="font-bold">Premier résultat</h3>
        </ResultCard>
        <ResultCard result-id="resultat-middle" position="middle">
          <h3 id="resultat-middle-title" class="font-bold">
            Résultat intermédiaire
          </h3>
        </ResultCard>
        <ResultCard result-id="resultat-last" position="last">
          <h3 id="resultat-last-title" class="font-bold">Dernier résultat</h3>
        </ResultCard>
        <br />
        <ResultCard result-id="resultat-single" position="single">
          <h3 id="resultat-single-title" class="font-bold">Résultat unique</h3>
        </ResultCard>
      </div>
    </Variant>
  </Story>
</template>
