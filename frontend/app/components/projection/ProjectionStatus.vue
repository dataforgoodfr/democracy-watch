<script setup lang="ts">
  import {
    ArrowDownToLine,
    Ban,
    Check,
    CircleQuestionMark,
    Clock,
    Undo2,
    UserX,
    X
  } from '@lucide/vue'
  import type { Component } from 'vue'
  import { Badge } from '@/components/ui/badge'

  const props = defineProps<{ status: string | null }>()

  const ICONS: Record<StatusKind, Component> = {
    pending: Clock,
    adopted: Check,
    rejected: X,
    inadmissible: Ban,
    withdrawn: Undo2,
    fallen: ArrowDownToLine,
    unsupported: UserX,
    other: CircleQuestionMark
  }

  const icon = computed(() => ICONS[statusKind(props.status)])
</script>

<template>
  <Badge
    as="span"
    :variant="statusVariant(status)"
    class="rounded-dw-sm text-[0.6875rem] font-bold tracking-wide uppercase"
  >
    <component :is="icon" data-icon="inline-start" aria-hidden="true" />
    {{ statusLabel(status) }}
  </Badge>
</template>
