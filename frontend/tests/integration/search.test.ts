import { mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import * as searchMockModule from '@/composables/useMockSearch'
import SearchPage from '@/pages/search.vue'

afterEach(() => {
  vi.restoreAllMocks()
})

it("affiche la requête présente dans l'URL", async () => {
  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=retraites'
  })
  expect(wrapper.get('[data-testid=search-query]').text()).toBe('retraites')
})

it('affiche une requête vide sans paramètre q', async () => {
  const wrapper = await mountSuspended(SearchPage, { route: '/search' })
  expect(wrapper.get('[data-testid=search-query]').text()).toBe('')
})

it('affiche le total, les compteurs et les sections de la recherche', async () => {
  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=pesticides'
  })
  await flushPromises()

  expect(wrapper.get('[data-testid=search-title]').text()).toContain(
    '128 résultats pour « pesticides »'
  )
  expect(wrapper.get('[data-testid=tab-law]').text()).toContain('6')
  expect(wrapper.get('[data-testid=tab-article]').text()).toContain('34')
  expect(wrapper.get('[data-testid=tab-amendment]').text()).toContain('88')
  expect(wrapper.find('[data-testid=search-section-law]').exists()).toBe(true)
  expect(wrapper.find('[data-testid=search-section-article]').exists()).toBe(
    true
  )
  expect(wrapper.find('[data-testid=search-section-amendment]').exists()).toBe(
    true
  )
})

it('affiche uniquement la catégorie sélectionnée dans l URL', async () => {
  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=pesticides&type=article'
  })
  await flushPromises()

  expect(
    wrapper.get('[data-testid=tab-article]').attributes('aria-current')
  ).toBe('page')
  expect(wrapper.find('[data-testid=search-section-article]').exists()).toBe(
    true
  )
  expect(wrapper.find('[data-testid=search-section-law]').exists()).toBe(false)
  expect(wrapper.find('[data-testid=search-section-amendment]').exists()).toBe(
    false
  )
  expect(wrapper.find('[data-testid=search-infinite-scroll]').exists()).toBe(
    true
  )
})

it('affiche un état de chargement tant que la recherche est en attente', async () => {
  const search = searchMockModule.searchMock
  let resolveSearch:
    ((response: Awaited<ReturnType<typeof search>>) => void) | undefined
  const pendingSearch = new Promise<Awaited<ReturnType<typeof search>>>(
    resolve => {
      resolveSearch = resolve
    }
  )
  vi.spyOn(searchMockModule, 'searchMock').mockReturnValue(pendingSearch)

  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=pesticides'
  })
  expect(wrapper.find('[data-testid=search-loading]').exists()).toBe(true)

  if (!resolveSearch) throw new Error('La recherche mockée est indisponible')
  resolveSearch(await search('pesticides'))
  await flushPromises()

  expect(wrapper.find('[data-testid=search-loading]').exists()).toBe(false)
  expect(wrapper.get('[data-testid=search-title]').text()).toContain('128')
})

it('affiche un message vide quand la recherche ne retourne aucun resultat', async () => {
  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=sans-resultat'
  })
  await flushPromises()

  expect(wrapper.get('[data-testid=search-no-results]').text()).toContain(
    'Aucun résultat trouvé'
  )
})

it('affiche une erreur et permet de relancer la recherche', async () => {
  const wrapper = await mountSuspended(SearchPage, {
    route: '/search?q=erreur'
  })
  await flushPromises()

  expect(wrapper.get('[data-testid=search-error]').text()).toContain(
    "La recherche n'a pas pu aboutir."
  )
  await wrapper.get('[data-testid=search-retry]').trigger('click')
  await flushPromises()

  expect(wrapper.find('[data-testid=search-error]').exists()).toBe(true)
})
