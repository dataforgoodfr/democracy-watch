<script setup lang="ts">
  import { Pill } from '@/components/ui/pill'
  import { ref } from 'vue'

  const label = ref('Pill')
</script>

<template>
  <Story title="UI/Pill" :layout="{ type: 'grid' }">
    <Variant title="Par défaut">
      <Pill>{{ label }}</Pill>
    </Variant>
    <Variant title="Sélectionné">
      <Pill selected>{{ label }}</Pill>
    </Variant>
  </Story>
</template>
