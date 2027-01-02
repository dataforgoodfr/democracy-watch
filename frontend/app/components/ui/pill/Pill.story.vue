<script setup lang="ts">
  import { Pill } from '@/components/ui/pill'
</script>

<template>
  <Story title="UI/Pill" :layout="{ type: 'grid' }">
    <Variant title="Par défaut">
      <Pill>Pill</Pill>
    </Variant>
    <Variant title="Sélectionné">
      <Pill selected>Pill</Pill>
    </Variant>
  </Story>
</template>
