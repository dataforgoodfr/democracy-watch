import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import SearchPage from '@/pages/search.vue'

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
