import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import Card from '@/components/core/Card.vue'

it('arrondit le haut et conserve une bordure en premiere position', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'first' }
  })

  expect(wrapper.classes()).toContain('rounded-t-dw-md')
  expect(wrapper.classes()).toContain('border-b-0')
})

it('ne met pas de bordure horizontale au milieu de la liste', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'middle' }
  })

  expect(wrapper.classes()).not.toContain('dw-border-defaut')
  expect(wrapper.classes()).not.toContain('border-t')
  expect(wrapper.classes()).not.toContain('border-b')
})

it('arrondit le bas en derniere position', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'last' }
  })

  expect(wrapper.classes()).toContain('rounded-b-dw-md')
  expect(wrapper.classes()).toContain('border-t-0')
})

it('arrondit une carte seule par defaut', async () => {
  const wrapper = await mountSuspended(Card)

  expect(wrapper.classes()).toContain('rounded-dw-md')
})
