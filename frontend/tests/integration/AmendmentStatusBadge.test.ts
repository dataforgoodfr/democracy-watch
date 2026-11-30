import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import AmendmentStatusBadge from '@/components/search/AmendmentStatusBadge.vue'
import type { AmendmentStatus } from '@/types/search'

it('associe les statuts API aux variantes semantiques du badge', async () => {
  const variants: Record<AmendmentStatus, string> = {
    'En attente': 'default',
    'En discussion': 'info',
    Adopté: 'success',
    Rejeté: 'error',
    Irrecevable: 'warning',
    Retiré: 'default',
    Tombé: 'default',
    'Non soutenu': 'default'
  }

  for (const status of Object.keys(variants) as AmendmentStatus[]) {
    const wrapper = await mountSuspended(AmendmentStatusBadge, {
      props: { status }
    })

    expect(wrapper.classes()).toContain(`dw-badge--${variants[status]}`)
    expect(wrapper.text()).toContain(status)
  }
})
