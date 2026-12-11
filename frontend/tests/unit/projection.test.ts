import { describe, expect, it } from 'vitest'
import type { Change, ProjectionAmendment } from '~/types/projection'
import {
  NEW_ARTICLES_ANCHOR,
  changeSummary,
  changeTarget,
  plural,
  countByAlinea,
  statusLabel
} from '~/utils/projection'

const change = (overrides: Partial<Change>): Change => ({
  article: '12',
  alinea_id: null,
  inserted_after: null,
  before: null,
  after: null,
  segments: [],
  ...overrides
})

const amendment = (uid: string, changes: Change[]): ProjectionAmendment => ({
  uid,
  number: uid,
  article: 'ART. 12',
  status: null,
  parent_uid: null,
  changes
})

describe('changeTarget', () => {
  it("vise l'alinéa modifié", () => {
    expect(changeTarget(change({ alinea_id: 'T:12:4' }))).toBe('T:12:4')
  })

  it("vise l'alinéa après lequel un alinéa est ajouté", () => {
    expect(changeTarget(change({ inserted_after: 'T:12:2' }))).toBe('T:12:2')
  })

  it("vise le titre de l'article pour un ajout en tête", () => {
    expect(changeTarget(change({ article: '5 BIS' }))).toBe('article-5-BIS')
  })

  it('vise les articles additionnels pour un article créé', () => {
    expect(changeTarget(change({ article: null }))).toBe(NEW_ARTICLES_ANCHOR)
  })
})

describe('countByAlinea', () => {
  it('compte une fois chaque amendement par alinéa touché', () => {
    const counts = countByAlinea([
      amendment('A', [
        change({ alinea_id: 'T:12:4' }),
        change({ alinea_id: 'T:12:4' })
      ]),
      amendment('B', [change({ alinea_id: 'T:12:4' })]),
      amendment('C', [change({ inserted_after: 'T:12:1' })])
    ])

    expect(Object.fromEntries(counts)).toEqual({ 'T:12:4': 2, 'T:12:1': 1 })
  })
})

describe('libellés', () => {
  it('affiche En attente pour un amendement sans sort', () => {
    expect(statusLabel(null)).toBe('En attente')
  })

  it('accorde au pluriel au-delà de un', () => {
    expect(plural(1, 'amdt')).toBe('1 amdt')
    expect(plural(3, 'amdt')).toBe('3 amdts')
  })

  it('résume les modifications projetées', () => {
    expect(changeSummary(amendment('A', []))).toBe('Non projeté')
    expect(changeSummary(amendment('A', [change({})]))).toBe('1 alinéa modifié')
  })
})
