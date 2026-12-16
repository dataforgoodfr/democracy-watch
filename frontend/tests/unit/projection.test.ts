import { describe, expect, it } from 'vitest'
import type { Change, ProjectionAmendment } from '~/types/projection'
import {
  alineaLabel,
  articleLabel,
  changeSummary,
  excerpt,
  plural,
  reasonLabel,
  countByAlinea,
  matchesSearch,
  statusKind,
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
  reason: null,
  instruction: null,
  changes
})

describe('excerpt', () => {
  const alineas = [1, 2, 3, 4, 5, 6, 7].map(rank => ({
    id: `T:12:${rank}`,
    text: `alinéa ${rank}`
  }))

  it('garde les alinéas modifiés avec un alinéa de contexte et résume le reste', () => {
    const lines = excerpt(alineas, new Set(['T:12:4']))

    expect(
      lines.map(line => (line.kind === 'gap' ? line.count : `al. ${line.rank}`))
    ).toEqual([2, 'al. 3', 'al. 4', 'al. 5', 2])
  })

  it('fusionne les contextes de deux alinéas proches', () => {
    const lines = excerpt(alineas, new Set(['T:12:1', 'T:12:3']))

    expect(lines.filter(line => line.kind === 'alinea')).toHaveLength(4)
    expect(lines.at(-1)).toEqual({ kind: 'gap', count: 3, after: 4 })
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

  it('garde tel quel un sort inconnu au lieu de le dire en attente', () => {
    expect(statusKind('Satisfait')).toBe('other')
    expect(statusLabel('Satisfait')).toBe('Satisfait')
  })

  it("explicite l'irrecevabilité financière de l'article 40", () => {
    expect(statusLabel('Irrecevable 40')).toBe('Irrecevable, art. 40')
    expect(statusVariant('Irrecevable 40')).toBe('warning')
  })

  it("traduit la raison du moteur et garde celle d'un autre algorithme", () => {
    expect(reasonLabel('citation_absente')).toBe('mots cités absents du texte')
    expect(reasonLabel('autre_raison')).toBe('autre_raison')
  })

  it("nomme un alinéa d'après son identifiant", () => {
    expect(alineaLabel('PIONANR5L17B0001:5-BIS:3')).toBe(
      "al. 3 de l'article 5 BIS"
    )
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
    expect(textNumber('PIONANR5L17B0001')).toBe('1')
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
    const four = ['1', '2', '3', '4'].map(rank =>
      change({ alinea_id: `T:12:${rank}` })
    )
    expect(changeSummary(amendment('A', four))).toBe(
      'al. 1, al. 2, al. 3 et 1 autre'
    )
  })

  it("cherche dans le numéro, l'auteur et l'article", () => {
    const found = { ...amendment('CE12', []), author: 'Mme Durand' }
    expect(matchesSearch(found, ' durand ')).toBe(true)
    expect(matchesSearch(found, 'ce12')).toBe(true)
    expect(matchesSearch(found, 'martin')).toBe(false)
  })
})
