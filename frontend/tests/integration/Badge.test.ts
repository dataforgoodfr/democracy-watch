import { mountSuspended } from '@nuxt/test-utils/runtime'
import { describe, expect, it } from 'vitest'
import { Badge } from '@/components/ui/badge'

describe('Badge', () => {
  it('affiche le libellé avec la variante par défaut', async () => {
    const badge = await mountSuspended(Badge, {
      slots: { default: 'En discussion' }
    })

    expect(badge.text()).toBe('En discussion')
    expect(badge.attributes('data-variant')).toBe('default')
    expect(badge.classes()).toContain('bg-neutral-900')
    expect(badge.find('[aria-hidden]').exists()).toBe(false)
  })

  it('conserve les couleurs personnalisées et le contenu du badge secondaire', async () => {
    const badge = await mountSuspended(Badge, {
      props: { variant: 'secondary', class: 'bg-green-100 text-green-950' },
      slots: {
        default: '<svg data-icon="inline-start" aria-hidden="true"></svg>Adopté'
      }
    })

    expect(badge.classes()).toContain('bg-green-100')
    expect(badge.classes()).not.toContain('bg-secondary')
    expect(badge.get('svg').attributes('data-icon')).toBe('inline-start')
    expect(badge.text()).toBe('Adopté')
  })
})
