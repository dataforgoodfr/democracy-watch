# 5. L'architecture

[← Les données](04-classes.md) · [Sommaire](README.md)

Le moteur suit une architecture hexagonale légère : un cœur pur, des adaptateurs au bord.

```mermaid
flowchart LR
    E["<b>__init__.py</b><br/>adaptateur"] --> U["<b>usecases.py</b><br/>preview, replay"]
    U --> L["<b>reading.py</b><br/>texte → actions"]
    U --> H["<b>attribution.py</b><br/>qui a écrit quoi"]
    H --> D
    L --> A["<b>actions.py</b><br/>les modifications"]
    A --> D["<b>domain.py</b><br/>les types"]
    A --> W["<b>writing.py</b><br/>la typographie"]
```

Une flèche veut dire « importe ». Aucune ne remonte.
[`test_architecture.py`](../../projection/algorithms/engine/test_architecture.py) le vérifie.

| Module | Contient | Ne connaît pas |
|---|---|---|
| `domain.py` | les types et le port `Action` | les autres modules |
| `writing.py` | les règles sur les chaînes | les autres modules |
| `actions.py` | une classe par modification | les formules des amendements |
| `reading.py` | les formules reconnues | l'ordre des votes |
| `attribution.py` | l'origine de chaque mot | les amendements |
| `usecases.py` | les deux cas d'usage | les champs de la source |
| `__init__.py` | la conversion depuis les données | les règles de modification |

## Les actions

Une action est un petit service indépendant. Elle reçoit un article et en rend un nouveau.

```python
class Action(Protocol):
    def apply(self, article: Article) -> Article: ...  # lève Refusal
```

| Action | Fait | Exemple de formule |
|---|---|---|
| `Replace` | remplace ou supprime des mots | substituer, supprimer les mots |
| `Insert` | ajoute des mots | après le mot, insérer ; compléter |
| `ReplaceTail` | réécrit ou supprime la fin | rédiger ainsi la fin |
| `InsertLines` | ajoute des alinéas | après l'alinéa 2, insérer |
| `ReplaceLines` | réécrit ou supprime des alinéas ou l'article | rédiger ainsi, supprimer |

Pour ajouter une modification : une classe dans `actions.py`, une formule dans `reading.py`, un test.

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
