import { mockNuxtImport, mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { beforeEach, expect, it, vi } from 'vitest'
import ProjectionPage from '@/pages/textes/[uid]/projection.vue'
import type { Projection } from '~/types/projection'
import { clearNuxtData } from '#imports'

const PROJECTION: Projection = {
  text_uid: 'PIONANR5L17B0001',
  title: 'Proposition de loi test',
  algorithm: 'engine',
  articles: [
    {
      number: 'PREMIER',
      deleted: false,
      unchanged: false,
      alineas: [
        {
          id: 'PIONANR5L17B0001:PREMIER:1',
          text: 'Le délai est de deux mois.'
        },
        { id: 'PIONANR5L17B0001:PREMIER:2', text: 'La demande est écrite.' }
      ]
    }
  ],
  amendments: [
    {
      uid: 'A1',
      number: 'CE1',
      article: 'ART. 1ER',
      status: 'Adopté',
      parent_uid: null,
      changes: [
        {
          article: 'PREMIER',
          alinea_id: 'PIONANR5L17B0001:PREMIER:1',
          inserted_after: null,
          before: 'Le délai est de deux mois.',
          after: 'Le délai est de trois mois.',
          segments: [
            ['=', 'Le délai est de'],
            ['-', ' deux'],
            ['+', ' trois'],
            ['=', ' mois.']
          ]
        }
      ]
    },
    {
      uid: 'A2',
      number: 'CE2',
      article: 'ART. 1ER',
      status: null,
      parent_uid: null,
      changes: [
        {
          article: 'PREMIER',
          alinea_id: null,
          inserted_after: 'PIONANR5L17B0001:PREMIER:2',
          before: null,
          after: 'Elle est motivée.',
          segments: [['+', 'Elle est motivée.']]
        }
      ]
    },
    {
      uid: 'A3',
      number: 'CE3',
      article: 'ART. 1ER',
      status: 'Rejeté',
      parent_uid: null,
      changes: []
    }
  ]
}

const { api } = vi.hoisted(() => ({
  api: vi.fn<(path: string, options: object) => Promise<Projection>>()
}))
mockNuxtImport('useApi', () => () => api)

beforeEach(() => {
  clearNuxtData()
  api.mockReset()
  api.mockResolvedValue(PROJECTION)
  Element.prototype.scrollIntoView = vi.fn<() => void>()
})

async function mountPage() {
  const wrapper = await mountSuspended(ProjectionPage, {
    route: '/textes/PIONANR5L17B0001/projection'
  })
  await flushPromises()
  return wrapper
}

const item = (wrapper: Awaited<ReturnType<typeof mountPage>>, number: string) =>
  wrapper
    .findAll('[data-testid=amendment]')
    .find(button => button.text().includes(number))!

it("demande la projection du texte de l'URL avec l'algorithme engine", async () => {
  await mountPage()

  expect(api).toHaveBeenCalledWith('/projections', {
    query: { text_uid: 'PIONANR5L17B0001', algorithm: 'engine' }
  })
})

it('affiche le texte alinéa par alinéa et les amendements', async () => {
  const wrapper = await mountPage()

  expect(wrapper.text()).toContain('Proposition de loi test')
  expect(wrapper.findAll('[data-testid=alinea]')).toHaveLength(2)
  expect(wrapper.get('[data-testid=count]').text()).toBe('3 amendements')
  expect(item(wrapper, 'CE2').text()).toContain('En attente')
  expect(item(wrapper, 'CE3').text()).toContain('Non projeté')
})

it("montre la modification d'un amendement sélectionné et y fait défiler", async () => {
  const wrapper = await mountPage()

  await item(wrapper, 'CE1').trigger('click')

  expect(wrapper.get('del').text()).toBe('deux')
  expect(wrapper.get('ins').text()).toBe('trois')
  expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
})

it("place un alinéa ajouté après l'alinéa qu'il suit", async () => {
  const wrapper = await mountPage()

  await item(wrapper, 'CE2').trigger('click')

  expect(wrapper.get('[data-testid=inserted]').text()).toBe('Elle est motivée.')
})

it("filtre les amendements sur l'alinéa choisi", async () => {
  const wrapper = await mountPage()

  await wrapper
    .get('[aria-label="Filtrer les amendements de l\'alinéa 1"]')
    .trigger('click')

  expect(wrapper.get('[data-testid=count]').text()).toBe('1 amendement')
  expect(wrapper.findAll('[data-testid=amendment]')).toHaveLength(1)
})

it('signale un texte introuvable', async () => {
  api.mockRejectedValue(Object.assign(new Error('404'), { statusCode: 404 }))

  const wrapper = await mountPage()

  expect(wrapper.get('[data-testid=error]').text()).toBe('Texte introuvable.')
})
