export type Segment = ['=' | '-' | '+', string]

export interface Alinea {
  id: string
  text: string
}

export interface ProjectionArticle {
  number: string
  deleted: boolean
  unchanged: boolean
  alineas: Alinea[]
}

export interface Change {
  article: string | null
  alinea_id: string | null
  inserted_after: string | null
  before: string | null
  after: string | null
  segments: Segment[]
}

export interface ProjectionAmendment {
  uid: string
  number: string
  article: string | null
  author: string | null
  status: string | null
  parent_uid: string | null
  changes: Change[]
}

export interface Projection {
  text_uid: string
  title: string
  algorithm: string
  articles: ProjectionArticle[]
  amendments: ProjectionAmendment[]
}

export interface Algorithms {
  default: string
  names: string[]
}
