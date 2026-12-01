<script setup lang="ts">
  import SearchExcerpt from '@/components/search/SearchExcerpt.vue'
</script>

<template>
  <Story title="Search/SearchExcerpt">
    <Variant title="Extrait avec termes mis en évidence">
      <p class="text-sm leading-6">
        <SearchExcerpt
          :segments="[
            { text: 'Un extrait de texte contenant ' },
            { text: 'les termes recherchés', highlighted: true },
            { text: ' pour les repérer rapidement.' }
          ]"
        />
      </p>
    </Variant>
    <Variant title="Extrait sans mise en évidence">
      <p class="text-sm leading-6">
        <SearchExcerpt
          :segments="[{ text: 'Un extrait de texte classique.' }]"
        />
      </p>
    </Variant>
  </Story>
</template>
