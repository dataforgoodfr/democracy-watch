import { describe, expect, it } from 'vitest'
import type { Change, ProjectionAmendment } from '~/types/projection'
import {
  NEW_ARTICLES_ANCHOR,
  articleLabel,
  changeSummary,
  changeTarget,
  plural,
  countByAlinea,
  matchesSearch,
  statusLabel,
  statusVariant,
  targetedArticle,
  textNumber,
  textType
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
  author: null,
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
    expect(statusVariant(null)).toBe('outline')
  })

  it("explicite l'irrecevabilité financière de l'article 40", () => {
    expect(statusLabel('Irrecevable 40')).toBe('Irrecevable, art. 40')
    expect(statusVariant('Irrecevable 40')).toBe('warning')
  })

  it("abrège l'article visé pour la liste", () => {
    expect(articleLabel('ART. PREMIER')).toBe('Art. 1er')
    expect(articleLabel('ART. 5 BIS')).toBe('Art. 5 BIS')
  })

  it("lit l'article visé par un amendement", () => {
    expect(targetedArticle('ART. 1ER')).toBe('PREMIER')
    expect(targetedArticle('ART. 5 BIS')).toBe('5 BIS')
    expect(targetedArticle(null)).toBeNull()
  })

  it("déduit le type et le numéro d'un texte de son uid", () => {
    expect(textType('PIONANR5L17B1326')).toBe('Proposition de loi')
    expect(textType('PRJLANR5L17BTC1191')).toBe('Texte de la commission')
    expect(textNumber('PRJLANR5L17BTC1191')).toBe('1191')
  })

  it('accorde au pluriel au-delà de un', () => {
    expect(plural(1, 'amdt')).toBe('1 amdt')
    expect(plural(3, 'amdt')).toBe('3 amdts')
  })

  it('résume les modifications projetées', () => {
    expect(changeSummary(amendment('A', []))).toBe('Non projeté')
    expect(
      changeSummary(
        amendment('A', [
          change({ alinea_id: 'T:12:4' }),
          change({ inserted_after: 'T:12:4' })
        ])
      )
    ).toBe("al. 4, après l'al. 4")
  })

  it("cherche dans le numéro, l'auteur et l'article", () => {
    const found = { ...amendment('CE12', []), author: 'Mme Durand' }
    expect(matchesSearch(found, ' durand ')).toBe(true)
    expect(matchesSearch(found, 'ce12')).toBe(true)
    expect(matchesSearch(found, 'martin')).toBe(false)
  })
})
