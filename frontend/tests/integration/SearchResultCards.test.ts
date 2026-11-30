import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, it } from 'vitest'
import AmendmentResultCard from '@/components/search/AmendmentResultCard.vue'
import ArticleResultCard from '@/components/search/ArticleResultCard.vue'
import LawResultCard from '@/components/search/LawResultCard.vue'
import fixture from '@/mocks/search-results.json'
import type {
  AmendmentSearchResult,
  ArticleSearchResult,
  LawSearchResult
} from '@/types/search'

const lawResult = fixture.results.law[0] as LawSearchResult
const articleResult = fixture.results.article[0] as ArticleSearchResult
const amendmentResult = fixture.results.amendment[0] as AmendmentSearchResult

it("affiche le type, la commission et l'extrait d'un texte de loi", async () => {
  const wrapper = await mountSuspended(LawResultCard, {
    props: { result: lawResult }
  })

  expect(wrapper.get('h3').text()).toContain(lawResult.title)
  expect(wrapper.text()).toContain(lawResult.kind)
  expect(wrapper.text()).toContain(lawResult.commission)
  expect(wrapper.find('mark').text()).toBe('pesticides')
  expect(wrapper.text()).toContain(lawResult.metadata)
  expect(wrapper.get('button').text()).toContain('Voir')
})

it("affiche les informations et les compteurs d'un article", async () => {
  const wrapper = await mountSuspended(ArticleResultCard, {
    props: { result: articleResult }
  })

  expect(wrapper.get('h3').text()).toContain(articleResult.number)
  expect(wrapper.get('h3').text()).toContain(articleResult.title)
  expect(wrapper.text()).toContain(articleResult.lawTitle)
  expect(wrapper.text()).toContain(articleResult.status)
  expect(wrapper.text()).toContain('15 amendements')
  expect(wrapper.text()).toContain('9 à venir')
  expect(wrapper.get('button').text()).toContain('Voir')
  expect(wrapper.get('button').html()).toContain('i-lucide:arrow-right')
})

it("affiche le groupe et les informations d'un amendement", async () => {
  const wrapper = await mountSuspended(AmendmentResultCard, {
    props: { result: amendmentResult }
  })

  expect(wrapper.get('h3').text()).toContain(amendmentResult.number)
  expect(wrapper.get('h3').text()).toContain(amendmentResult.group)
  expect(wrapper.text()).toContain(amendmentResult.articleReference)
  expect(wrapper.text()).toContain(amendmentResult.duplicateLabel)
  expect(wrapper.text()).toContain(amendmentResult.commission)
  expect(wrapper.text()).toContain(amendmentResult.opinions)
  expect(wrapper.text()).toContain(amendmentResult.summary)
  expect(wrapper.text()).toContain(amendmentResult.status)
  expect(wrapper.get('button').text()).toContain('Voir')
  expect(wrapper.find('h3 [aria-hidden="true"]').exists()).toBe(true)
})

it('masque les metadonnees facultatives absentes', async () => {
  const lawWithoutMetadata: LawSearchResult = {
    id: lawResult.id,
    type: lawResult.type,
    kind: lawResult.kind,
    title: lawResult.title,
    excerpt: lawResult.excerpt
  }
  const articleWithoutMetadata: ArticleSearchResult = {
    id: articleResult.id,
    type: articleResult.type,
    number: articleResult.number,
    title: articleResult.title,
    lawTitle: articleResult.lawTitle,
    excerpt: articleResult.excerpt
  }
  const amendmentWithoutMetadata: AmendmentSearchResult = {
    id: amendmentResult.id,
    type: amendmentResult.type,
    number: amendmentResult.number,
    group: amendmentResult.group,
    lawTitle: amendmentResult.lawTitle,
    articleReference: amendmentResult.articleReference,
    excerpt: amendmentResult.excerpt
  }

  const [lawWrapper, articleWrapper, amendmentWrapper] = await Promise.all([
    mountSuspended(LawResultCard, { props: { result: lawWithoutMetadata } }),
    mountSuspended(ArticleResultCard, {
      props: { result: articleWithoutMetadata }
    }),
    mountSuspended(AmendmentResultCard, {
      props: { result: amendmentWithoutMetadata }
    })
  ])

  expect(lawWrapper.get('h3').text()).toContain(lawResult.title)
  expect(lawWrapper.text()).not.toContain('Affaires économiques')
  expect(lawWrapper.text()).not.toContain('PJL n° 2436')
  expect(articleWrapper.get('h3').text()).toContain(articleResult.title)
  expect(articleWrapper.text()).not.toContain('Texte adopté en commission')
  expect(articleWrapper.text()).not.toContain('Résumé généré automatiquement')
  expect(articleWrapper.text()).not.toContain('15 amendements')
  expect(amendmentWrapper.get('h3').text()).toContain(amendmentResult.number)
  expect(amendmentWrapper.find('h3 [title]').exists()).toBe(false)
  expect(amendmentWrapper.text()).not.toContain('Identique à 2 amendements')
  expect(amendmentWrapper.text()).not.toContain(
    'Commission des affaires économiques'
  )
  expect(amendmentWrapper.text()).not.toContain('Avis commission')
  expect(amendmentWrapper.text()).not.toContain('Résumé généré automatiquement')
  expect(amendmentWrapper.find('.dw-badge--success').exists()).toBe(false)
})

it('affiche le bon chip pour un amendement rejete', async () => {
  const wrapper = await mountSuspended(AmendmentResultCard, {
    props: { result: { ...amendmentResult, status: 'Rejeté' } }
  })

  const statusChip = wrapper.get('.dw-badge--error')
  expect(statusChip.text()).toContain('Rejeté')
  expect(statusChip.html()).toContain('i-lucide:x')
})
