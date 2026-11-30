import { mountSuspended } from '@nuxt/test-utils/runtime'
import { afterEach, expect, it, vi } from 'vitest'
import SearchInfiniteScroll from '@/components/search/SearchInfiniteScroll.vue'
import SearchResultSection from '@/components/search/SearchResultSection.vue'
import SearchTypeTabs from '@/components/search/SearchTypeTabs.vue'
import fixture from '@/mocks/search-results.json'
import type {
  ArticleSearchResult,
  LawSearchResult,
  SearchCounts
} from '@/types/search'

const counts: SearchCounts = { law: 6, article: 34, amendment: 88 }
const articleResults = fixture.results.article.slice(
  0,
  2
) as ArticleSearchResult[]

afterEach(() => {
  vi.unstubAllGlobals()
})

it('affiche les onglets et leurs compteurs avec les types anglais dans les liens', async () => {
  const wrapper = await mountSuspended(SearchTypeTabs, {
    route: '/search?q=pesticides&type=all',
    props: {
      query: 'pesticides',
      selected: 'all',
      total: 128,
      counts
    }
  })

  expect(wrapper.get('[data-testid=tab-all]').text()).toContain('Tout - 128')
  expect(wrapper.get('[data-testid=tab-law]').text()).toContain(
    'Textes de loi - 6'
  )
  expect(wrapper.get('[data-testid=tab-article]').text()).toContain(
    'Articles - 34'
  )
  expect(wrapper.get('[data-testid=tab-amendment]').text()).toContain(
    'Amendements - 88'
  )
  expect(wrapper.get('[data-testid=tab-all]').attributes('aria-current')).toBe(
    'page'
  )
  expect(wrapper.get('[data-testid=tab-all]').classes()).toContain(
    'dw-tag--selected'
  )
  expect(wrapper.get('[data-testid=tab-article]').attributes('href')).toBe(
    '/search?q=pesticides&type=article'
  )
})

it('affiche une section avec son compteur, ses resultats et le lien de filtre', async () => {
  const wrapper = await mountSuspended(SearchResultSection, {
    route: '/search?q=pesticides',
    props: {
      category: 'article',
      title: 'Articles',
      query: 'pesticides',
      count: counts.article,
      results: articleResults
    }
  })

  expect(wrapper.get('h2').text()).toBe('Articles')
  expect(wrapper.get('h2').element.parentElement?.textContent).toContain('34')
  expect(wrapper.get('[data-testid=view-all-article]').text()).toContain(
    'Voir les 34'
  )
  expect(wrapper.get('[data-testid=view-all-article]').attributes('href')).toBe(
    '/search?q=pesticides&type=article'
  )
  expect(wrapper.findAll('[data-testid=results-article] > li')).toHaveLength(2)
  expect(wrapper.text()).toContain(articleResults[0]?.title)
  expect(wrapper.findAll('article > div')).toHaveLength(2)
  expect(wrapper.find('article > div').classes()).toContain('rounded-t-dw-md')
  expect(wrapper.findAll('article > div')[1]?.classes()).toContain(
    'rounded-b-dw-md'
  )
})

it('espace les textes de loi dans la liste', async () => {
  const wrapper = await mountSuspended(SearchResultSection, {
    route: '/search?q=pesticides',
    props: {
      category: 'law',
      title: 'Textes de loi',
      query: 'pesticides',
      count: 1,
      results: [fixture.results.law[0] as LawSearchResult]
    }
  })

  expect(wrapper.get('[data-testid=results-law]').classes()).toContain(
    'gap-dw-3v'
  )
})

it('charge la suite au defilement sans emettre plusieurs demandes en cours', async () => {
  const observers: MockIntersectionObserver[] = []

  class MockIntersectionObserver {
    target: Element | undefined

    constructor(private readonly callback: IntersectionObserverCallback) {
      observers.push(this)
    }

    observe(target: Element) {
      this.target = target
    }

    disconnect() {}

    trigger(target: Element) {
      this.callback(
        [{ isIntersecting: true, target } as IntersectionObserverEntry],
        this as unknown as IntersectionObserver
      )
    }
  }

  vi.stubGlobal('IntersectionObserver', MockIntersectionObserver)

  const wrapper = await mountSuspended(SearchInfiniteScroll, {
    props: { hasMore: true, loading: false }
  })
  const target = wrapper.get('[data-testid=search-infinite-scroll]').element
  const observer = observers.find(candidate => candidate.target === target)
  if (!observer) throw new Error("L'observateur de defilement manque")

  observer.trigger(target)
  expect(wrapper.emitted('load-more')).toHaveLength(1)

  await wrapper.setProps({ loading: true })
  observer.trigger(target)
  expect(wrapper.emitted('load-more')).toHaveLength(1)

  await wrapper.setProps({ loading: false })
  await wrapper.setProps({ hasMore: false })
  observer.trigger(target)
  expect(wrapper.emitted('load-more')).toHaveLength(1)
})
