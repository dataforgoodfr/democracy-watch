# Moteur de projection des amendements

Quand l'Assemblée nationale examine un texte de loi, elle vote des amendements.
Chaque amendement est une instruction rédigée en français :

> À l'alinéa 1, substituer au mot : « bleu » le mot : « vert ».

Ce moteur lit ces instructions et les applique. À partir des articles d'un texte et
des amendements adoptés, il produit :

- le **texte** de chaque article après les votes ;
- un **diff** où chaque passage inséré ou supprimé nomme l'amendement responsable ;
- un **résultat** par amendement : appliqué, ou en échec avec la raison.

Le moteur est déterministe : une grammaire et un petit modèle d'édition, écrits à
la main. Quand il ne sait pas lire une instruction, ou ne trouve pas exactement ce
qu'elle vise, il laisse l'article tel quel et signale l'échec.

[DESIGN.md](DESIGN.md) explique comment il fonctionne et pourquoi.

## Utiliser en ligne de commande

```bash
text="Le ciel est bleu."
amendment="À l'alinéa 1, substituer au mot : « bleu » le mot : « vert »."

uv run python -m projection.algorithms.amendix project "$text" "$amendment"
# Le ciel est vert.

uv run python -m projection.algorithms.amendix project --diff "$text" "$amendment"
# Le ciel est [-1:bleu][+1:vert].
```

`project` prend l'article, puis un ou plusieurs amendements dans l'ordre du vote.
`--diff` numérote les amendements dans cet ordre. `--trace` affiche en plus l'article
après chaque amendement, sur la sortie d'erreur. Si un amendement échoue, les autres
s'appliquent quand même, l'erreur va sur la sortie d'erreur et le code de retour
est 1.

Quatre autres commandes montrent ce que chaque étape fait d'une instruction. C'est le
moyen le plus rapide de comprendre pourquoi un amendement échoue :

| Commande | Affiche |
|---|---|
| `repair "$amendment"` | l'instruction une fois corrigés les guillemets manquants et les nombres d'alinéas erronés |
| `parse "$amendment"` | l'instruction sous forme d'arbre (`--strict` : sans correction) |
| `bind "$amendment"` | le même arbre, où « le même alinéa » et les renvois semblables sont explicités |
| `resolve "$text" "$amendment"` | les passages visés dans l'article, ici `[12:16] 'bleu'` |

Les cinq commandes lisent l'amendement sur l'entrée standard s'il n'est pas donné.

### Exemple complet

Un article de quatre alinéas et trois amendements :

```bash
article="L'article 5 est ainsi rédigé :
« Le juge statue dans un délai de trois mois.
« Le délai court à compter du dépôt.
« Un décret fixe les modalités. »"

uv run python -m projection.algorithms.amendix project --diff "$article" \
  "À l'alinéa 2, substituer au mot : « trois » le mot : « deux »." \
  "Compléter l'alinéa 3 par les mots : « de la demande »." \
  "Supprimer l'alinéa 4."
```

```
L'article 5 est ainsi rédigé :
« Le juge statue dans un délai de [-1:trois][+1:deux] mois.
« Le délai court à compter du dépôt[+2: de la demande].[+3: »]
[-3:« Un décret fixe les modalités. »]
```

L'amendement 2 complète l'alinéa avant son point final. L'amendement 3 supprime le dernier
alinéa cité : le guillemet fermant passe donc au précédent, et le diff le lui attribue.

## Utiliser depuis Python

### Un article

```python
from projection.algorithms.amendix.pipeline import Amendment, project

result = project(
    "Le ciel est bleu.\nL'herbe est verte.",
    [
        Amendment("12", "À l'alinéa 1, substituer au mot : « bleu » le mot : « gris »."),
        Amendment("15", "Supprimer l'alinéa 9."),
    ],
)

result.text      # "Le ciel est gris.\nL'herbe est verte."
result.diff      # par alinéa, un tuple de fragments Kept, Written et Deleted
result.outcomes  # 12 : Applied ; 15 : Failed (« resolve: missing target »)
```

- L'article est en texte brut, un alinéa par ligne.
- Les amendements s'appliquent dans l'ordre de la liste. Les numéros d'alinéa
  désignent toujours l'article **tel que fourni**, quoi qu'en aient fait les
  amendements précédents.
- Un `Amendment` peut porter des sous-amendements, en paires `(nom, instruction)`.
  Ils modifient le texte de l'amendement avant son application.
- `project` attend un texte normalisé : apostrophes droites, espaces ordinaires et
  guillemets « ». Passer les articles par `preprocess.normalize_text`, et les
  amendements, en HTML ou en texte brut, par `preprocess.preprocess`. Sinon, un
  amendement qui contient une apostrophe typographique est signalé comme illisible.

### Un texte entier

```python
from projection.algorithms.amendix.stage import project_stage

articles = [{"numero": "1er", "lignes": ["Le ciel est bleu."], "supprime": False}]
amendments = [{
    "uid": "AMANR5L17PO838901BTC0702P0D1N000012",
    "numero": "12",
    "article_vise": "ART. 1ER",
    "sort": "Adopté",
    "date_sort": "2026-01-15T10:00:00",
    "dispositif": "<p>À l’alinéa 1, substituer au mot : « bleu » le mot : « gris ».</p>",
}]

for number, projected in project_stage(articles, amendments):
    number              # "1er"
    projected.text      # "Le ciel est gris."
    projected.diff
    projected.outcomes
```

`project_stage` traite une *étape* : un examen du texte, en commission ou en séance. Il
garde les amendements adoptés, les trie dans l'ordre du vote, les groupe par article,
normalise les textes et applique le tout. Il renvoie le numéro et le résultat de chaque
article, dans l'ordre du texte :

- Un article supprimé reste dans la liste, avec un texte vide.
- Un article qu'aucun amendement ne vise garde son texte et n'a pas d'`outcomes`.
- Les articles créés par un amendement viennent en fin de liste, sans numéro (`None`).
- Avec `trace=True`, chaque `Outcome` donne aussi le texte après l'amendement.

**`project_stage` ne signale pas les amendements adoptés qu'il n'a pas essayés** : ceux
dont l'article n'est pas dans le texte, ceux qui modifient l'intitulé d'un titre ou d'un
chapitre, et les doublons d'un amendement identique.

#### Données d'entrée

Les articles et les amendements sont de simples dictionnaires. Seuls ces champs sont
lus.

| Champ d'un article | Contenu |
|---|---|
| `numero` | numéro de l'article : `"1er"`, `"5 bis"` |
| `lignes` | ses alinéas, dans l'ordre |
| `supprime` | `True` si l'article est déjà supprimé du texte |

| Champ d'un amendement | Contenu |
|---|---|
| `uid` | identifiant unique (obligatoire). Il indique aussi l'organe qui a examiné l'amendement et, avec `D2`, une seconde délibération |
| `numero` | numéro affiché, repris dans les diffs et les erreurs |
| `article_vise` | cible : `"ART. 5"`, ou `"APRÈS ART. 5"` / `"AVANT ART. 5"` pour un nouvel article |
| `dispositif` | l'instruction, en HTML ou en texte brut |
| `sort` | résultat du vote. Seul `"Adopté"` est retenu |
| `date_sort`, `numero_ordre` | heure du vote et ordre de dépôt, qui donnent l'ordre du vote |
| `parent_uid` | pour un sous-amendement, l'`uid` de l'amendement qu'il modifie |
| `id_identique` | commun aux amendements identiques, appliqués une seule fois |
| `texte_ref` | identifiant du texte de loi, qui sert à écarter les amendements publiés deux fois |

### Quand un amendement échoue

Un amendement s'applique en entier ou pas du tout. S'il échoue, l'article reste tel
quel et les suivants s'appliquent quand même. Un sous-amendement en échec est ignoré, et
figure dans `Applied.skipped`. L'erreur donne l'étape qui a échoué, la raison et les
lignes de l'instruction en cause.

## Travailler sur le moteur

```bash
uv run pytest projection/algorithms/amendix
uv run python -m projection.eval.run amendix   # ses scores sur le corpus
```

Le code est rangé dans l'ordre où il traite un amendement, et chaque étape ne dépend
que des précédentes :

| Chemin | Rôle |
|---|---|
| `parse/` | instruction → arbre d'opérations |
| `resolve/` | cibles → positions dans l'article d'origine |
| `apply/` | modifications → article projeté et diff |
| `pipeline.py` | enchaîne ces étapes pour un article (`project`) |
| `plan.py`, `stage.py` | organisent une étape entière (`project_stage`) |
| `preprocess.py`, `assemblee.py` | texte et conventions de nommage de l'Assemblée |

Dans les commentaires, une référence comme
`AC1154, art. 2 de DLR5L16N47697:commission` désigne un cas réel : l'amendement,
l'article, puis le dossier législatif et l'étape. `dev` est le jeu d'étapes passées
sur lequel les règles ont été vérifiées.
