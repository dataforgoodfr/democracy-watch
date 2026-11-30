import { describe, expect, it } from 'vitest'
import { searchMock } from '@/composables/useMockSearch'

describe('recherche mockée', () => {
  it('retourne les totaux et un aperçu par type', async () => {
    const response = await searchMock('pesticides écoles')

    expect(response.mode).toBe('all')
    if (response.mode !== 'all') return

    expect(response.total).toBe(128)
    expect(response.counts).toEqual({ law: 6, article: 34, amendment: 88 })
    expect(response.sections.law).toHaveLength(2)
    expect(response.sections.article).toHaveLength(2)
    expect(response.sections.amendment).toHaveLength(2)
  })

  it('retourne un résultat vide pour une requête blanche ou dédiée', async () => {
    const blankResponse = await searchMock('   ')
    const emptyResponse = await searchMock('sans-resultat')

    expect(blankResponse.total).toBe(0)
    expect(emptyResponse.total).toBe(0)
    expect(emptyResponse.counts).toEqual({ law: 0, article: 0, amendment: 0 })
  })

  it('simule une erreur pour le scénario prévu', async () => {
    await expect(searchMock('erreur')).rejects.toThrow(
      "La recherche n'a pas pu aboutir."
    )
  })

  it('charge les pages suivantes sans doublon puis s arrete', async () => {
    const firstPage = await searchMock('pesticides', 'article', 0, 2)
    const nextPage = await searchMock('pesticides', 'article', 2, 2)

    expect(firstPage.mode).toBe('category')
    expect(nextPage.mode).toBe('category')
    if (firstPage.mode !== 'category' || nextPage.mode !== 'category') return

    expect(firstPage.items).toHaveLength(2)
    expect(firstPage.hasMore).toBe(true)
    expect(nextPage.items).toHaveLength(1)
    expect(nextPage.hasMore).toBe(false)
    expect(firstPage.items.map(item => item.id)).not.toContain(
      nextPage.items[0]?.id
    )
  })
})
