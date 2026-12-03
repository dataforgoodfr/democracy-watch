<script setup lang="ts">
  import { Button } from '@/components/ui/button'
</script>

<template>
  <Story title="UI/Button">
    <Variant title="Par défaut">
      <Button variant="default">Par défaut</Button>
    </Variant>
    <Variant title="Contour">
      <Button variant="outline">Contour</Button>
    </Variant>
    <Variant title="Secondaire">
      <Button variant="secondary">Secondaire</Button>
    </Variant>
    <Variant title="Fantôme">
      <Button variant="ghost">Fantôme</Button>
    </Variant>
    <Variant title="Destructif">
      <Button variant="destructive">Destructif</Button>
    </Variant>
    <Variant title="Lien">
      <Button variant="link">Lien</Button>
    </Variant>
  </Story>
</template>
