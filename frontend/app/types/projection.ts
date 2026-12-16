import type { components } from '~/types/api'

type Schemas = components['schemas']

export type Projection = Schemas['Projection']
export type ProjectionArticle = Schemas['Article']
export type ProjectionAmendment = Schemas['Amendment']
export type Alinea = Schemas['Alinea']
export type Change = Schemas['AlineaChange']
export type Segment = Change['segments'][number]
export type Algorithms = Schemas['Algorithms']
