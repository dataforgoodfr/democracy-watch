import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import Badge from '@/components/core/Badge.vue'
import Tag from '@/components/core/Tag.vue'

it('applique une variante semantique et une taille au badge', async () => {
  const wrapper = await mountSuspended(Badge, {
    props: { variant: 'success', size: 'md', pill: true },
    slots: { default: 'Adopté' }
  })

  expect(wrapper.classes()).toContain('dw-badge--success')
  expect(wrapper.classes()).toContain('dw-badge--md')
  expect(wrapper.classes()).toContain('rounded-dw-pilule')
  expect(wrapper.text()).toBe('Adopté')
})

it('affiche les états du tag et emet la suppression', async () => {
  const wrapper = await mountSuspended(Tag, {
    props: { state: 'removable' },
    slots: { default: 'Mot-clé' }
  })

  expect(wrapper.classes()).toContain('dw-tag--removable')
  await wrapper.get('button').trigger('click')
  expect(wrapper.emitted('remove')).toHaveLength(1)
})
