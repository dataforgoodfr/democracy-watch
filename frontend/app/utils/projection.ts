import type { BadgeVariants } from '@/components/ui/badge'
import type { Alinea, Change, ProjectionAmendment } from '~/types/projection'

export const NEW_ARTICLES_ANCHOR = 'articles-additionnels'

export type StatusKind =
  | 'pending'
  | 'adopted'
  | 'rejected'
  | 'inadmissible'
  | 'withdrawn'
  | 'fallen'
  | 'unsupported'
  | 'other'

export type ChangeKind = 'Suppression' | 'Ajout' | 'Modification'

const STATUS_KINDS: Record<string, StatusKind> = {
  Adopté: 'adopted',
  Rejeté: 'rejected',
  Irrecevable: 'inadmissible',
  'Irrecevable 40': 'inadmissible',
  Retiré: 'withdrawn',
  Tombé: 'fallen',
  'Non soutenu': 'unsupported'
}

const STATUS_VARIANTS: Record<StatusKind, BadgeVariants['variant']> = {
  pending: 'outline',
  adopted: 'success',
  rejected: 'destructive',
  inadmissible: 'warning',
  withdrawn: 'secondary',
  fallen: 'secondary',
  unsupported: 'secondary',
  other: 'outline'
}

export function statusKind(status: string | null): StatusKind {
  if (!status) return 'pending'
  return STATUS_KINDS[status] ?? 'other'
}

export function statusLabel(status: string | null): string {
  if (status === 'Irrecevable 40') return 'Irrecevable, art. 40'
  return statusKind(status) === 'pending' ? 'En attente' : (status ?? '')
}

// Les raisons du moteur (engine) ; celles d'un autre algorithme sont affichées telles quelles.
const REASONS: Record<string, string> = {
  non_compris: 'dispositif non compris',
  article_introuvable: 'article visé introuvable',
  cible_introuvable: 'alinéa visé introuvable',
  cible_disparue: 'article déjà réécrit ou supprimé',
  citation_absente: 'mots cités absents du texte',
  citation_multiple: 'mots cités présents plusieurs fois',
  bloc_incoherent: 'dispositif incohérent',
  sous_amende: 'sous-amendé',
  sous_amendement: 'sous-amendement, non projeté seul'
}

export function reasonLabel(reason: string): string {
  return REASONS[reason] ?? reason
}

export function statusVariant(status: string | null): BadgeVariants['variant'] {
  return STATUS_VARIANTS[statusKind(status)]
}

export function plural(count: number, word: string): string {
  return `${count} ${word}${count > 1 ? 's' : ''}`
}

export function articleAnchor(number: string): string {
  return `article-${number.split(' ').join('-')}`
}

export function alineaRank(id: string): number {
  return Number(id.split(':').at(-1))
}

export function alineaLabel(id: string): string {
  const [, article = '', rank = ''] = id.split(':')
  return `al. ${rank} de l'article ${article.split('-').join(' ')}`
}

export function insertionKey(change: Change): string {
  return change.inserted_after ?? `debut:${change.article}`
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

export type ExcerptLine =
  | { kind: 'alinea'; alinea: Alinea; rank: number }
  | { kind: 'gap'; count: number; after: number }

export function excerpt(
  alineas: Alinea[],
  focus: Set<string>,
  context = 1
): ExcerptLine[] {
  const shown = new Set<number>()
  alineas.forEach((alinea, index) => {
    if (!focus.has(alinea.id)) return
    for (let near = index - context; near <= index + context; near++)
      shown.add(near)
  })
  const lines: ExcerptLine[] = []
  let gap = 0
  alineas.forEach((alinea, index) => {
    if (!shown.has(index)) {
      gap++
      return
    }
    if (gap) lines.push({ kind: 'gap', count: gap, after: index - gap })
    gap = 0
    lines.push({ kind: 'alinea', alinea, rank: index + 1 })
  })
  if (gap) lines.push({ kind: 'gap', count: gap, after: alineas.length - gap })
  return lines
}

export function targetedArticle(label: string | null): string | null {
  const number = label?.match(/^ART\.\s+(.+)$/)?.[1]?.trim()
  if (!number) return null
  return /^1 ?ER$/.test(number) ? 'PREMIER' : number
}

export function articleLabel(label: string | null): string {
  return (label ?? '')
    .replace(/\bART\./, 'Art.')
    .replace(/\b(PREMIER|1 ?ER)\b/, '1er')
}

export function changeKind(amendment: ProjectionAmendment): ChangeKind | null {
  const { changes } = amendment
  if (changes.length === 0) return null
  if (changes.every(c => c.after === null)) return 'Suppression'
  if (changes.every(c => c.before === null)) return 'Ajout'
  return 'Modification'
}

export function changePlace(change: Change): string {
  if (change.article === null) return 'article additionnel'
  if (change.alinea_id) return `al. ${alineaRank(change.alinea_id)}`
  if (change.inserted_after)
    return `après l'al. ${alineaRank(change.inserted_after)}`
  return "début de l'article"
}

export function changeSummary(amendment: ProjectionAmendment): string {
  const count = amendment.changes.length
  if (count === 0) return 'Non projeté'
  const places = amendment.changes.map(changePlace)
  return count > 3
    ? `${places.slice(0, 3).join(', ')} et ${plural(count - 3, 'autre')}`
    : places.join(', ')
}

export function textType(uid: string): string {
  if (/BTC\d+$/.test(uid)) return 'Texte de la commission'
  if (uid.startsWith('PRJL')) return 'Projet de loi'
  if (uid.startsWith('PION')) return 'Proposition de loi'
  return 'Texte'
}

export function textNumber(uid: string): string | null {
  const digits = uid.match(/B(?:TC)?(\d+)$/)?.[1]
  return digits ? String(Number(digits)) : null
}

export function matchesSearch(
  amendment: ProjectionAmendment,
  search: string
): boolean {
  const needle = search.trim().toLowerCase()
  if (!needle) return true
  return [amendment.number, amendment.author ?? '', amendment.article ?? '']
    .join(' ')
    .toLowerCase()
    .includes(needle)
}
