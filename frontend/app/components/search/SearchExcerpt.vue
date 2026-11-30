<script setup lang="ts">
  import type { SearchTextSegment } from '@/types/search'

  defineProps<{ segments: SearchTextSegment[] }>()
</script>

<template>
  <template v-for="(segment, index) in segments" :key="index">
    <mark
      v-if="segment.highlighted"
      class="bg-transparent font-semibold text-(--dw-texte-accent)"
    >
      {{ segment.text }}
    </mark>
    <span v-else>{{ segment.text }}</span>
  </template>
</template>
