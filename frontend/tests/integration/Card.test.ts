import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import Card from '@/components/core/Card.vue'

it('arrondit le haut et conserve une bordure en premiere position', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'first' }
  })

  expect(wrapper.classes()).toContain('rounded-t-dw-md')
  expect(wrapper.classes()).toContain('dw-border-defaut')
  expect(wrapper.classes()).not.toContain('-mt-px')
})

it('superpose les bordures au milieu de la liste', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'middle' }
  })

  expect(wrapper.classes()).toContain('dw-border-defaut')
  expect(wrapper.classes()).toContain('-mt-px')
})

it('arrondit le bas en derniere position', async () => {
  const wrapper = await mountSuspended(Card, {
    props: { position: 'last' }
  })

  expect(wrapper.classes()).toContain('rounded-b-dw-md')
  expect(wrapper.classes()).toContain('dw-border-defaut')
  expect(wrapper.classes()).toContain('-mt-px')
})

it('arrondit une carte seule par defaut', async () => {
  const wrapper = await mountSuspended(Card)

  expect(wrapper.classes()).toContain('rounded-dw-md')
})
