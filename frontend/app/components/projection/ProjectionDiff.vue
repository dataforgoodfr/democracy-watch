<script setup lang="ts">
  import type { Segment } from '~/types/projection'

  defineProps<{ segments: Segment[] }>()
</script>

<template>
  <span>
    <template v-for="([op, text], index) in segments" :key="index">
      <del
        v-if="op === '-'"
        class="text-dw-erreur line-through decoration-dw-erreur"
        >{{ text }}</del
      >
      <ins
        v-else-if="op === '+'"
        class="font-medium text-dw-texte-accent no-underline"
        >{{ text }}</ins
      >
      <span v-else>{{ text }}</span>
    </template>
  </span>
</template>
