import { mockNuxtImport, mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { beforeEach, expect, it, vi } from 'vitest'
import ProjectionPage from '@/pages/textes/[uid]/projection.vue'
import type { Algorithms, Projection } from '~/types/projection'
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
    },
    {
      number: '2',
      deleted: false,
      unchanged: false,
      alineas: [{ id: 'PIONANR5L17B0001:2:1', text: 'Le décret est pris.' }]
    }
  ],
  amendments: [
    {
      uid: 'A1',
      number: 'CE1',
      article: 'ART. 1ER',
      author: 'Mme Durand',
      status: 'Adopté',
      parent_uid: null,
      reason: null,
      instruction: null,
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
      author: 'M. Martin',
      status: null,
      parent_uid: null,
      reason: null,
      instruction: null,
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
      author: null,
      status: 'Rejeté',
      parent_uid: null,
      reason: 'citation_absente',
      instruction: 'Supprimer le mot : « absent ».',
      changes: []
    },
    {
      uid: 'A4',
      number: 'CE4',
      article: 'ART. 1ER',
      author: 'Mme Petit',
      status: 'Irrecevable 40',
      parent_uid: null,
      reason: null,
      instruction: null,
      changes: [
        {
          article: 'PREMIER',
          alinea_id: 'PIONANR5L17B0001:PREMIER:1',
          inserted_after: null,
          before: 'Le délai est de deux mois.',
          after: 'Le délai est de six mois.',
          segments: [
            ['=', 'Le délai est de'],
            ['-', ' deux'],
            ['+', ' six'],
            ['=', ' mois.']
          ]
        }
      ]
    }
  ]
}

const ALGORITHMS: Algorithms = {
  default: 'engine',
  names: ['engine', 'regex_v1']
}

const { api } = vi.hoisted(() => ({
  api: vi.fn<(path: string, options?: object) => Promise<unknown>>()
}))
mockNuxtImport('useApi', () => () => api)

beforeEach(() => {
  clearNuxtData()
  api.mockReset()
  api.mockImplementation(async path =>
    path === '/projections/algorithms' ? ALGORITHMS : PROJECTION
  )
  HTMLElement.prototype.scrollTo = vi.fn<() => void>()
})

async function mountPage(query = '') {
  const wrapper = await mountSuspended(ProjectionPage, {
    route: `/textes/PIONANR5L17B0001/projection${query}`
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

it("revient à engine si l'algorithme de l'URL est inconnu", async () => {
  await mountPage('?algorithme=inconnu')

  expect(api).toHaveBeenLastCalledWith('/projections', {
    query: { text_uid: 'PIONANR5L17B0001', algorithm: 'engine' }
  })
})

it('liste les amendements et invite à en choisir un', async () => {
  const wrapper = await mountPage()

  expect(wrapper.text()).toContain('Proposition de loi test')
  expect(wrapper.text()).toContain('Sélectionnez un amendement')
  expect(wrapper.findAll('[data-testid=alinea]')).toHaveLength(0)
  expect(wrapper.get('[data-testid=count]').text()).toBe('4 amendements')
  expect(item(wrapper, 'CE2').text()).toContain('En attente')
  expect(item(wrapper, 'CE3').text()).toContain('Non projeté')
  expect(item(wrapper, 'CE4').text()).toContain('Irrecevable, art. 40')
  expect(item(wrapper, 'CE1').text()).toContain('Mme Durand')
})

it("ne montre que l'article modifié par l'amendement sélectionné", async () => {
  const wrapper = await mountPage()

  await item(wrapper, 'CE1').trigger('click')

  expect(wrapper.get('del').text()).toBe('deux')
  expect(wrapper.get('ins').text()).toBe('trois')
  expect(wrapper.text()).toContain('Article PREMIER')
  expect(wrapper.text()).not.toContain('Le décret est pris.')
  expect(wrapper.findAll('[data-testid=alinea]')).toHaveLength(2)
})

it("signale un amendement que l'algorithme n'a pas projeté", async () => {
  const wrapper = await mountPage()

  await item(wrapper, 'CE3').trigger('click')

  const message = wrapper.get('[data-testid=not-projected]').text()
  expect(message).toContain("n'a pas su projeter l'amendement n°CE3")
  expect(message).toContain('mots cités absents du texte')
  expect(message).toContain('« Supprimer le mot : « absent ». »')
})

it("place un alinéa ajouté après l'alinéa qu'il suit", async () => {
  const wrapper = await mountPage()

  await item(wrapper, 'CE2').trigger('click')

  expect(wrapper.get('[data-testid=inserted] ins').text()).toBe(
    'Elle est motivée.'
  )
})

it("filtre les amendements sur l'alinéa choisi", async () => {
  const wrapper = await mountPage()
  await item(wrapper, 'CE1').trigger('click')

  await wrapper
    .get('[aria-label="Filtrer les amendements de l\'alinéa 1"]')
    .trigger('click')

  expect(wrapper.get('[data-testid=count]').text()).toBe('2 amendements')
  expect(wrapper.findAll('[data-testid=amendment]')).toHaveLength(2)
  expect(wrapper.get('[data-testid=alinea-filter]').text()).toContain(
    "al. 1 de l'article PREMIER"
  )

  await wrapper
    .get('[aria-label="Retirer le filtre sur l\'alinéa"]')
    .trigger('click')

  expect(wrapper.get('[data-testid=count]').text()).toBe('4 amendements')
})

it('recherche un amendement par auteur', async () => {
  const wrapper = await mountPage()

  await wrapper.get('[data-testid=amendment-search]').setValue('martin')

  expect(wrapper.get('[data-testid=count]').text()).toBe('1 amendement')
  expect(item(wrapper, 'CE2').exists()).toBe(true)
})

it("affiche l'algorithme utilisé dans le sélecteur", async () => {
  const wrapper = await mountPage()

  expect(api).toHaveBeenCalledWith('/projections/algorithms')
  expect(wrapper.get('[data-testid=algorithm]').text()).toContain('engine')
})

it('signale un texte introuvable', async () => {
  api.mockRejectedValue(Object.assign(new Error('404'), { statusCode: 404 }))

  const wrapper = await mountPage()

  expect(wrapper.get('[data-testid=error]').text()).toBe('Texte introuvable.')
})
