import type { BadgeVariants } from '@/components/ui/badge'
import type { Change, ProjectionAmendment } from '~/types/projection'

export const NEW_ARTICLES_ANCHOR = 'articles-additionnels'

export function articleAnchor(number: string): string {
  return `article-${number.split(' ').join('-')}`
}

export function insertionKey(change: Change): string {
  return change.inserted_after ?? `debut:${change.article}`
}

export function changeTarget(change: Change): string {
  if (change.article === null) return NEW_ARTICLES_ANCHOR
  return (
    change.alinea_id ?? change.inserted_after ?? articleAnchor(change.article)
  )
}

export function touchedAlineas(amendment: ProjectionAmendment): Set<string> {
  return new Set(
    amendment.changes
      .flatMap(c => [c.alinea_id, c.inserted_after])
      .filter(id => id !== null)
  )
}

export function countByAlinea(
  amendments: ProjectionAmendment[]
): Map<string, number> {
  const counts = new Map<string, number>()
  for (const amendment of amendments) {
    for (const id of touchedAlineas(amendment))
      counts.set(id, (counts.get(id) ?? 0) + 1)
  }
  return counts
}

export function plural(count: number, word: string): string {
  return `${count} ${word}${count > 1 ? 's' : ''}`
}

export function statusLabel(status: string | null): string {
  return status ?? 'En attente'
}

export function statusVariant(status: string | null): BadgeVariants['variant'] {
  if (status === 'Adopté') return 'default'
  if (status === 'Rejeté') return 'destructive'
  if (status === null) return 'outline'
  return 'secondary'
}

export function changeSummary(amendment: ProjectionAmendment): string {
  const count = amendment.changes.length
  if (count === 0) return 'Non projeté'
  return count === 1 ? '1 alinéa modifié' : `${count} alinéas modifiés`
}
