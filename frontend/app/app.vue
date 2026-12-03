<script setup lang="ts">
  const siteName = 'Democracy Watch'
  useHead({
    titleTemplate: title => (title ? `${title} · ${siteName}` : siteName)
  })
</script>

<template>
  <div>
    <NuxtLayout>
      <NuxtPage />
    </NuxtLayout>
  </div>
</template>
