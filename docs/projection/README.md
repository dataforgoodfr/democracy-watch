# Moteur de projection

Le moteur prend un texte de loi et les amendements déposés dessus. Il rend le texte tel qu'il
devrait être après le vote.

```mermaid
flowchart LR
    T["Articles du texte"] --> E["<b>Moteur</b>"]
    A["Amendements"] --> E
    E --> R["Articles projetés"]
    E --> D["Un diff<br/>par amendement"]
```

## La règle d'or

**Le moteur ne devine pas.** S'il ne comprend pas une instruction, ou ne peut pas l'appliquer, il
laisse tout l'amendement de côté. L'article garde son texte, et le patch de l'amendement dit pourquoi.

## Un exemple

Article premier, avant le vote :

| Alinéa | Texte |
|---|---|
| 1 | Le délai est de deux mois. |
| 2 | La demande est écrite. |
| 3 | Le préfet peut refuser. |

Trois amendements adoptés :

1. À l'alinéa 1, substituer au mot : « deux », le mot : « trois ».
2. Après l'alinéa 2, insérer l'alinéa suivant : « Elle est motivée. »
3. À l'alinéa 3, après le mot : « préfet », insérer les mots : « , après avis, ».

Après le vote :

| Alinéa | Texte |
|---|---|
| 1 | Le délai est de **trois** mois. |
| 2 | La demande est écrite. |
| 3 | **Elle est motivée.** |
| 4 | Le préfet**, après avis,** peut refuser. |

Le troisième amendement vise « l'alinéa 3 » du texte de départ. Il modifie la bonne phrase, même
si elle est maintenant en quatrième position.

## Voir ce que change un amendement

```python
from projection.algorithms.engine.domain import Amendment
from projection.algorithms.engine.usecases import preview

amendment = Amendment(
    uid="A1",
    label="ART. 1ER",
    lines=("À l’alinéa 1, substituer au mot : « deux », le mot : « trois ».",),
)

patch = preview({"PREMIER": ["Le délai est de deux mois."]}, amendment)
patch.rows[0].segments
# [('=', 'Le délai est de'), ('-', ' deux'), ('+', ' trois'), ('=', ' mois.')]
```

## Savoir qui a écrit quoi

```python
from dataclasses import replace

from projection.algorithms.engine.usecases import replay

projection = replay({"PREMIER": ["Le délai est de deux mois."]}, [replace(amendment, adopted=True)])
for span in projection.blame("PREMIER")[0]:
    print((span.text, span.added_by, span.removed_by))
# ('Le délai est de', None, None)
# (' deux', None, 'A1')
# (' trois', 'A1', None)
# (' mois.', None, None)
```

## Projeter un texte entier

```python
from projection.algorithms.engine import Engine

articles = [{"numero": "PREMIER", "lignes": ["Le délai est de deux mois."]}]
amendment = {
    "uid": "A1",
    "article_vise": "ART. 1ER",
    "dispositif": "<p>À l’alinéa 1, substituer au mot : « deux », le mot : « trois ».</p>",
    "sort": "Adopté",
    "parent_uid": None,
    "date_sort": "2026-01-15",
}

Engine().predict(articles, [amendment])
# [{'numero': 'PREMIER', 'lignes': ['Le délai est de trois mois.'], 'supprime': False}]
```

Pour mesurer ses résultats, voir [le système d'évaluation](../systeme-eval.md).

## Le code

Tout est dans [`projection/algorithms/engine/`](../../projection/algorithms/engine/) :

| Fichier | Rôle |
|---|---|
| [`reading.py`](../../projection/algorithms/engine/reading.py) | Comprendre les amendements |
| [`actions.py`](../../projection/algorithms/engine/actions.py) | Modifier un article |
| [`usecases.py`](../../projection/algorithms/engine/usecases.py) | Prévisualiser et rejouer |
| [`attribution.py`](../../projection/algorithms/engine/attribution.py) | Dire qui a écrit quoi |
| [`__init__.py`](../../projection/algorithms/engine/__init__.py) | Brancher l'évaluation |
| [`test_engine.py`](../../projection/algorithms/engine/test_engine.py) | Les formules vérifiées |
| [`test_patch.py`](../../projection/algorithms/engine/test_patch.py) | Les diffs et les refus vérifiés |
| [`test_attribution.py`](../../projection/algorithms/engine/test_attribution.py) | L'attribution vérifiée |

Le découpage complet est dans [l'architecture](05-architecture.md).

## Pour aller plus loin

1. [L'algorithme](01-algorithme.md) : les grandes étapes.
2. [La lecture](02-lecture.md) : les formules comprises.
3. [L'application](03-application.md) : comment le texte est modifié.
4. [Les données](04-classes.md) : ce que manipule le code.
5. [L'architecture](05-architecture.md) : les modules, les actions et le patch.
