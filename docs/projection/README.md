# Moteur de projection

Le moteur prend un texte de loi et les amendements déposés dessus. Il rend le texte tel qu'il
devrait être après le vote.

```mermaid
flowchart LR
    T["Articles du texte"] --> E["<b>Engine.predict</b>"]
    A["Amendements"] --> E
    E --> R["Articles projetés"]
```

## La règle d'or

**Le moteur ne devine pas.** S'il ne comprend pas une instruction, ou ne peut pas l'appliquer, il
laisse tout l'amendement de côté. Il ne le signale pas : l'article garde simplement son texte.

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

## L'utiliser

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
| [`__init__.py`](../../projection/algorithms/engine/__init__.py) | Les appliquer |
| [`test_engine.py`](../../projection/algorithms/engine/test_engine.py) | Les exemples vérifiés |

## Pour aller plus loin

1. [L'algorithme](01-algorithme.md) : les grandes étapes.
2. [La lecture](02-lecture.md) : les formules comprises.
3. [L'application](03-application.md) : comment le texte est modifié.
4. [Les données](04-classes.md) : ce que manipule le code.
