import fixture from '@/mocks/search-results.json'
import type {
  SearchAllResponse,
  SearchCategory,
  SearchCategoryResponse,
  SearchCounts,
  SearchFilter,
  SearchResponse,
  SearchResult,
  SearchSections
} from '@/types/search'

const emptyCounts: SearchCounts = { law: 0, article: 0, amendment: 0 }
const categories: SearchCategory[] = ['law', 'article', 'amendment']
const emptyQuery = fixture.scenarios.emptyQuery
const errorQuery = fixture.scenarios.errorQuery

export async function searchMock(
  query: string,
  filter: SearchFilter = 'all',
  offset = 0,
  pageSize = 2
): Promise<SearchResponse> {
  const normalizedQuery = query.trim().toLocaleLowerCase('fr-FR')

  if (!normalizedQuery || normalizedQuery === emptyQuery) {
    return createEmptyResponse(query, filter, offset)
  }

  if (normalizedQuery === errorQuery) {
    throw new Error(fixture.scenarios.errorMessage)
  }

  if (filter === 'all') {
    const sections = Object.fromEntries(
      categories.map(category => [
        category,
        fixture.results[category].slice(0, pageSize)
      ])
    ) as SearchSections

    const response: SearchAllResponse = {
      mode: 'all',
      query,
      total: fixture.total,
      counts: fixture.counts,
      sections
    }

    return response
  }

  const results = fixture.results[filter]
  const pageOffset = Math.max(0, offset)
  const pageEnd = pageOffset + Math.max(1, pageSize)
  const response: SearchCategoryResponse = {
    mode: 'category',
    query,
    total: fixture.total,
    counts: fixture.counts,
    category: filter,
    offset: pageOffset,
    items: results.slice(pageOffset, pageEnd) as SearchResult[],
    hasMore: pageEnd < results.length
  }

  return response
}

function createEmptyResponse(
  query: string,
  filter: SearchFilter,
  offset: number
): SearchResponse {
  if (filter === 'all') {
    const sections: SearchSections = { law: [], article: [], amendment: [] }
    return { mode: 'all', query, total: 0, counts: emptyCounts, sections }
  }

  return {
    mode: 'category',
    query,
    total: 0,
    counts: emptyCounts,
    category: filter,
    offset: Math.max(0, offset),
    items: [],
    hasMore: false
  }
}
