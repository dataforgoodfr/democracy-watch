<script setup lang="ts">
  import { Button, type ButtonVariants } from '@/components/ui/button'

  const variants = [
    'default',
    'outline',
    'secondary',
    'ghost',
    'destructive',
    'link'
  ]
  const sizes = [
    'default',
    'xs',
    'sm',
    'lg',
    'icon',
    'icon-xs',
    'icon-sm',
    'icon-lg'
  ]

  function initState() {
    return {
      variant: 'default' as ButtonVariants['variant'],
      size: 'default' as ButtonVariants['size']
    }
  }
</script>

<template>
  <Story title="UI/Button" :layout="{ type: 'grid' }">
    <Variant title="Variantes">
      <div class="flex flex-wrap items-center gap-2">
        <Button variant="default">Par défaut</Button>
        <Button variant="outline">Contour</Button>
        <Button variant="secondary">Secondaire</Button>
        <Button variant="ghost">Fantôme</Button>
        <Button variant="destructive">Destructif</Button>
        <Button variant="link">Lien</Button>
      </div>
    </Variant>
    <Variant title="Tailles">
      <div class="flex flex-wrap items-center gap-2">
        <Button variant="default" size="xs">Très petit</Button>
        <Button variant="default" size="sm">Petit</Button>
        <Button variant="default" size="default">Par défaut</Button>
        <Button variant="default" size="lg">Grand</Button>
        <Button variant="default" size="icon-xs" aria-label="Icône très petite"
          >+</Button
        >
        <Button variant="default" size="icon-sm" aria-label="Icône petite"
          >+</Button
        >
        <Button variant="default" size="icon" aria-label="Icône">+</Button>
        <Button variant="default" size="icon-lg" aria-label="Icône grande"
          >+</Button
        >
      </div>
    </Variant>
    <Variant title="Personnalisable" :init-state="initState">
      <template #default="{ state }">
        <Button :variant="state.variant" :size="state.size">
          Props interactives
        </Button>
      </template>
      <template #controls="{ state }">
        <HstSelect
          v-model="state.variant"
          title="Variante"
          :options="variants"
        />
        <HstSelect v-model="state.size" title="Taille" :options="sizes" />
      </template>
    </Variant>
  </Story>
</template>
