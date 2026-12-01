<script setup lang="ts">
  import Card from '@/components/core/Card.vue'
</script>

<template>
  <Story title="Core/Card">
    <Variant title="Liste">
      <div class="p-dw-4v">
        <div class="flex flex-col">
          <Card position="first" class="p-dw-4v">Premier element</Card>
          <Card position="middle" class="p-dw-4v">Element du milieu</Card>
          <Card position="last" class="p-dw-4v">Dernier element</Card>
        </div>
      </div>
    </Variant>
    <Variant title="Element seul">
      <div class="p-dw-4v">
        <Card class="p-dw-4v">Carte seule</Card>
      </div>
    </Variant>
  </Story>
</template>
