<script setup lang="ts">
  import type { AmendmentStatus } from '@/types/search'

  const statuses: AmendmentStatus[] = [
    'En attente',
    'En discussion',
    'Adopté',
    'Rejeté',
    'Irrecevable',
    'Retiré',
    'Tombé',
    'Non soutenu'
  ]
</script>

<template>
  <Story title="Search/AmendmentStatusBadge">
    <Variant title="Statuts des amendements">
      <div class="flex flex-wrap items-center gap-2 p-dw-4v">
        <SearchAmendmentStatusBadge
          v-for="status in statuses"
          :key="status"
          :status="status"
        />
      </div>
    </Variant>
  </Story>
</template>
