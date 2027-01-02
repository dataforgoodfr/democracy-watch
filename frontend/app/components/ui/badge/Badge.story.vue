<script setup lang="ts">
  import { Badge, type BadgeVariants } from '@/components/ui/badge'
  import { Check, Clock, MessagesSquare, X } from '@lucide/vue'
  const softColors = [
    'bg-pink-100 text-pink-950',
    'bg-purple-100 text-purple-950',
    'bg-indigo-100 text-indigo-950',
    'bg-green-100 text-green-950',
    'bg-orange-100 text-orange-950'
  ]
  const variants = [
    'default',
    'secondary',
    'destructive',
    'outline',
    'ghost',
    'link'
  ]
  const icons = {
    Horloge: Clock,
    Discussion: MessagesSquare,
    Validation: Check,
    Croix: X
  }
  function initState() {
    return {
      variant: 'default' as BadgeVariants['variant'],
      label: 'En discussion',
      icon: 'Aucune'
    }
  }
</script>

<template>
  <Story title="UI/Badge" :layout="{ type: 'grid' }">
    <Variant title="Variantes">
      <div
        class="grid grid-cols-[auto_1fr] items-center gap-x-8 gap-y-6 text-sm font-medium text-muted-foreground"
      >
        <span>Default</span>
        <Badge>Default</Badge>
        <span>Secondary</span>
        <Badge variant="secondary">Secondary</Badge>
        <span>Colored</span>
        <div class="flex flex-wrap gap-1">
          <Badge
            v-for="color in softColors"
            :key="color"
            variant="secondary"
            :class="color"
            >Soft</Badge
          >
        </div>
        <span>Destructive</span>
        <Badge variant="destructive">Destructive</Badge>
        <span>Outline</span>
        <Badge variant="outline">Outline</Badge>
        <span>Ghost</span>
        <Badge variant="ghost">Ghost</Badge>
        <span>Avec icône</span>
        <Badge
          >Icon<MessagesSquare data-icon="inline-end" aria-hidden="true"
        /></Badge>
        <span>Lien</span>
        <Badge variant="link" as="a" href="#badge">Link</Badge>
      </div>
    </Variant>
    <Variant title="Personnalisable" :init-state="initState">
      <template #default="{ state }">
        <Badge :variant="state.variant">
          <component
            v-if="state.icon in icons"
            :is="icons[state.icon as keyof typeof icons]"
            data-icon="inline-start"
            aria-hidden="true"
          />
          {{ state.label }}
        </Badge>
      </template>
      <template #controls="{ state }">
        <HstText v-model="state.label" title="Libellé" />
        <HstSelect
          v-model="state.variant"
          title="Variante"
          :options="variants"
        />
        <HstSelect
          v-model="state.icon"
          title="Icône"
          :options="['Aucune', ...Object.keys(icons)]"
        />
      </template>
    </Variant>
  </Story>
</template>
