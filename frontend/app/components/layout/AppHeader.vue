<script setup lang="ts">
  import AppLogo from '@/components/layout/AppLogo.vue'
  import AppSearchBar from '@/components/search/AppSearchBar.vue'
</script>

<template>
  <header class="border-b border-(--dw-bordure-defaut) bg-(--dw-fond-marque)">
    <div
      class="mx-auto flex max-w-360 flex-col gap-4 px-4 py-4 md:flex-row md:items-center md:gap-8 md:px-10"
    >
      <AppLogo />
      <AppSearchBar class="md:flex-1" />
    </div>
  </header>
</template>
