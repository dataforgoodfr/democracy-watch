# 4. Les données

[← L'application](03-application.md) · [Sommaire](README.md) · [L'architecture →](05-architecture.md)

Code : [`domain.py`](../../projection/algorithms/engine/domain.py), sauf `Projection`
([`usecases.py`](../../projection/algorithms/engine/usecases.py)) et `Span`
([`attribution.py`](../../projection/algorithms/engine/attribution.py)).

## Une action

Chaque formule devient une [action](05-architecture.md#les-actions). Ses champs répondent à des
questions simples :

| Champ | Question | Exemple |
|---|---|---|
| `alineas` | Quels alinéas ? | `(2,)` |
| `sentence` | Quelle phrase ? | `-1` pour la dernière |
| `anchor` | Près de quels mots ? | `"deux"` |
| `rank` | Quelle occurrence ? | `2` pour la seconde |
| `side` | De quel côté ? (`InsertWords`, `InsertLines`) | `"after"` |
| `new`, `lines` | Quoi mettre ? Les suppressions n'en ont pas. | `"trois"` |

« À l'alinéa 2, substituer au mot : « deux », le mot : « trois ». » donne :

```python
ReplaceWords(alineas=(2,), sentence=None, anchor="deux", rank=None, new="trois")
```

## Un article en cours de modification

C'est une suite de `Line`, dans l'ordre du texte :

| Champ | Contenu |
|---|---|
| `key` | identifiant de la ligne, jamais réutilisé |
| `slot` | alinéa d'origine, et place : avant, lui-même, après |
| `text` | le texte, ou `None` si la ligne est retirée |

Une ligne retirée reste dans la suite. Le diff peut donc la montrer.

## Un patch

| Champ | Contenu |
|---|---|
| `uid` | l'amendement |
| `article` | son numéro ; `None` pour un article nouveau |
| `rows` | une `Row` par ligne de l'article ; vide en cas de refus |
| `reason` | la raison du refus, sinon `None` |
| `instruction` | l'instruction refusée |
| `subamended` | des sous-amendements adoptés ne sont pas appliqués |
| `subamendments` | les sous-amendements adoptés appliqués à l'amendement |

Une `Row` porte `alinea` (numéro d'origine, `None` si la ligne a été ajoutée), `before` et `after`.
`segments` découpe la différence mot à mot : `=` gardé, `-` retiré, `+` ajouté.

## L'attribution

`replay` rend une `Projection` :

| Champ | Contenu |
|---|---|
| `articles` | les articles après le vote |
| `patches` | un patch par amendement adopté |
| `initial` | les articles avant le vote |
| `history` | par article, chaque amendement appliqué et l'état obtenu |

`blame(numéro)` rend les lignes de l'article en `Span` :

| Champ | Contenu |
|---|---|
| `text` | des mots consécutifs de même origine |
| `added_by` | l'amendement qui les a écrits ; `None` : texte initial |
| `removed_by` | l'amendement qui les a retirés ; `None` : toujours là |

## Les raisons de refus

| Valeur | Sens |
|---|---|
| `non_compris` | une formule n'est pas reconnue |
| `article_introuvable` | l'article visé n'est pas dans le texte |
| `cible_introuvable` | l'alinéa ou la phrase n'existe pas |
| `cible_disparue` | un vote précédent a retiré ou réécrit la cible |
| `citation_absente` | les mots cités ne sont pas là |
| `citation_multiple` | les mots cités apparaissent plusieurs fois |
| `bloc_incoherent` | les alinéas désignés ne se suivent pas |
| `sous_amende` | des mots sous-amendés (`replay`) |
| `sous_amendement` | il modifie un amendement, pas le texte (`preview`) |
