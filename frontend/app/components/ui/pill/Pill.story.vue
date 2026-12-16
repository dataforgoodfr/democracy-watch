<script setup lang="ts">
  import { Pill } from '@/components/ui/pill'
  import { ref } from 'vue'

  const label = ref('Affaires économiques')
  const selected = ref(false)
</script>

<template>
  <Story title="UI/Pill" :layout="{ type: 'grid' }">
    <Variant title="États">
      <div class="grid gap-6">
        <div class="flex flex-wrap items-center gap-3">
          <div class="grid gap-2">
            <span class="text-sm text-muted-foreground">Par défaut</span>
            <Pill>{{ label }}</Pill>
          </div>
          <div class="grid gap-2">
            <span class="text-sm text-muted-foreground">Survolé</span>
            <Pill class="!border-neutral-400 !bg-neutral-100">{{ label }}</Pill>
          </div>
          <div class="grid gap-2">
            <span class="text-sm text-muted-foreground">Sélectionné</span>
            <Pill selected>{{ label }}</Pill>
          </div>
          <div class="grid gap-2">
            <span class="text-sm text-muted-foreground"
              >Sélectionné et survolé</span
            >
            <Pill selected class="!bg-neutral-500">{{ label }}</Pill>
          </div>
        </div>
      </div>
    </Variant>
    <Variant title="Interactif">
      <div class="grid justify-items-start gap-3">
        <Pill v-model:selected="selected">{{ label }}</Pill>
        <HstText v-model="label" title="Libellé" />
        <HstCheckbox v-model="selected" title="Sélectionné" />
      </div>
    </Variant>
  </Story>
</template>
