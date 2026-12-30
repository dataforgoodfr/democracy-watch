# 5. L'architecture

[← Les données](04-classes.md) · [Sommaire](README.md)

Le moteur suit une architecture hexagonale légère : un cœur pur, des adaptateurs au bord.

```mermaid
flowchart LR
    E["<b>__init__.py</b><br/>adaptateur"] --> U["<b>usecases.py</b><br/>preview, replay"]
    U --> L["<b>reading.py</b><br/>texte → actions"]
    U --> H["<b>attribution.py</b><br/>qui a écrit quoi"]
    U --> A
    H --> D
    L --> A["<b>actions/</b><br/>les modifications"]
    A --> D["<b>domain.py</b><br/>les types"]
    A --> W["<b>writing.py</b><br/>la typographie"]
```

Une flèche veut dire « dépend de ». Les dépendances descendent vers `domain.py` et `writing.py`,
jamais l'inverse. [`test_architecture.py`](../../projection/algorithms/engine/test_architecture.py)
liste les imports permis.

| Module | Contient | Ne connaît pas |
|---|---|---|
| `domain.py` | les types et le port `Action` | les autres modules |
| `writing.py` | les règles sur les chaînes | les autres modules |
| `actions/` | une classe par verbe et par granularité | les formules des amendements |
| `reading.py` | les formules reconnues | l'ordre des votes |
| `attribution.py` | l'origine de chaque mot | les amendements |
| `usecases.py` | les deux cas d'usage | les champs de la source |
| `__init__.py` | la conversion depuis les données (champs, HTML) | les règles de modification |

## Les actions

Une action est un petit service indépendant. Elle reçoit un article et en rend un nouveau.

```python
class Action(Protocol):
    def apply(self, article: Article) -> Article: ...  # lève Refusal
```

Chaque action est un verbe appliqué à une granularité : des mots, la fin d'un passage, des
alinéas ou l'article.

| Granularité | Remplacer | Supprimer | Insérer |
|---|---|---|---|
| mots ([`words.py`](../../projection/algorithms/engine/actions/words.py)) | `ReplaceWords` | `DeleteWords` | `InsertWords` |
| fin d'un passage (`words.py`) | `RewriteTail` | `DeleteTail` | |
| alinéas ([`lines.py`](../../projection/algorithms/engine/actions/lines.py)) | `RewriteLines` | `DeleteLines` | `InsertLines` |
| article (`lines.py`) | `RewriteArticle` | `DeleteArticle` | |

| Action | Exemple de formule |
|---|---|
| `ReplaceWords` | substituer au mot : « deux » le mot : « trois » ; rédiger ainsi la phrase |
| `DeleteWords` | supprimer les mots ; supprimer la dernière phrase |
| `InsertWords` | après le mot, insérer ; au début, insérer ; compléter |
| `RewriteTail` | après le mot : « est », rédiger ainsi la fin de l'alinéa |
| `DeleteTail` | après le mot : « est », supprimer la fin de l'alinéa |
| `RewriteLines` | rédiger ainsi l'alinéa 2 |
| `DeleteLines` | supprimer l'alinéa 2 |
| `InsertLines` | après l'alinéa 2, insérer l'alinéa suivant |
| `RewriteArticle` | rédiger ainsi cet article ; rétablir cet article |
| `DeleteArticle` | supprimer cet article |

Les actions sur des mots partagent `WordAction`, qui trouve l'alinéa, la phrase et l'ancre :
chacune ne dit que le passage qu'elle remplace. Après `RewriteArticle` ou `DeleteArticle`, les
amendements suivants ne peuvent plus modifier l'article.

Pour ajouter une modification : une classe dans `actions/`, une formule dans `reading.py`, un test.

## Les cas d'usage

| Fonction | Question de l'utilisateur | Rend |
|---|---|---|
| `preview(texts, amendment)` | Que changerait cet amendement ? | un `Patch` |
| `replay(texts, amendments)` | Que donne le vote, et qui a changé quoi ? | les articles et la liste des `Patch` |

`preview` accepte tout amendement, voté ou non, et l'applique au texte de départ.

`replay` applique les adoptés dans l'ordre du vote.

## Le patch

Un `Patch` est le résultat d'un amendement sur un article. C'est soit un diff, soit un refus.

```mermaid
flowchart LR
    M(["Amendement"]) --> Q{"Toutes les actions<br/>réussissent ?"}
    Q -- oui --> R["<b>rows</b><br/>l'article ligne à ligne,<br/>avant et après"]
    Q -- non --> N["<b>reason</b><br/>pourquoi, et quelle<br/>instruction"]
```

`replay` garde les patchs dans l'ordre et chaque état des articles. C'est l'historique, d'où vient
[l'attribution](04-classes.md#lattribution).
