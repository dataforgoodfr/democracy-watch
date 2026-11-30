export type SearchCategory = 'law' | 'article' | 'amendment'

export type SearchFilter = 'all' | SearchCategory

export interface SearchCounts {
  law: number
  article: number
  amendment: number
}

export interface SearchTextSegment {
  text: string
  highlighted?: boolean
}

interface SearchResultBase {
  id: string
  type: SearchCategory
  excerpt: SearchTextSegment[]
}

export interface LawSearchResult extends SearchResultBase {
  type: 'law'
  kind: string
  commission?: string
  title: string
  metadata?: string
}

export interface ArticleSearchResult extends SearchResultBase {
  type: 'article'
  number: string
  title: string
  lawTitle: string
  status?: string
  summary?: string
  amendmentCount?: number
  upcomingCount?: number
}

export type AmendmentStatus =
  | 'En attente'
  | 'En discussion'
  | 'Adopté'
  | 'Rejeté'
  | 'Irrecevable'
  | 'Retiré'
  | 'Tombé'
  | 'Non soutenu'

export interface AmendmentSearchResult extends SearchResultBase {
  type: 'amendment'
  number: string
  group: string
  authors?: string
  parties?: string
  lawTitle: string
  articleReference: string
  status?: AmendmentStatus
  duplicateLabel?: string
  commission?: string
  opinions?: string
  summary?: string
}

export type SearchResult =
  LawSearchResult | ArticleSearchResult | AmendmentSearchResult

export type SearchSections = Record<SearchCategory, SearchResult[]>

export interface SearchAllResponse {
  mode: 'all'
  query: string
  total: number
  counts: SearchCounts
  sections: SearchSections
}

export interface SearchCategoryResponse {
  mode: 'category'
  query: string
  total: number
  counts: SearchCounts
  category: SearchCategory
  offset: number
  items: SearchResult[]
  hasMore: boolean
}

export type SearchResponse = SearchAllResponse | SearchCategoryResponse
