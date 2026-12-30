# Système d'évaluation de la projection

L'évaluation mesure à quel point un algorithme de projection devine le texte officiel. On lui
donne le texte d'entrée d'une étape et les amendements déposés dessus ; on compare sa prédiction,
article par article, au texte que l'Assemblée a réellement produit. L'algorithme ne voit jamais
la sortie officielle.

## Les pièces

| Fichier | Rôle |
|---|---|
| [`projection/algorithms/`](../projection/algorithms/) | Les algorithmes, un dossier chacun, et `PRODUCTION`, l'algorithme de prod |
| [`projection/eval/run.py`](../projection/eval/run.py) | La commande d'évaluation |
| [`projection/eval/metrics/`](../projection/eval/metrics/) | Les métriques et le calcul des scores |
| [`scripts/eval_corpus.py`](../scripts/eval_corpus.py) | Télécharger ou publier le corpus |
| [`.github/workflows/eval.yml`](../.github/workflows/eval.yml) | La CI (`main` et PR) |

## 1. Écrire un algorithme

Règle : **un dossier par algorithme**, au nom de l'algorithme, avec tout ce qui lui appartient
(code, données, tests). Un algorithme défini dans un fichier seul est refusé par l'évaluation.
Pour améliorer un algorithme existant : modifier son dossier.

**a. Créer le dossier** `projection/algorithms/mon_algo/`, et y écrire `__init__.py` :

```python
from projection.algorithms.base import Algorithm
from projection.eval.formats import CorpusArticle


class MonAlgo(Algorithm):
    """Ce que fait l'algorithme, en une phrase."""

    name = "mon_algo"  # le nom du dossier, celui donné à la commande

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        # entree : les articles du texte d'entrée ; amendements : ceux déposés dessus.
        # Renvoie les articles prédits pour le texte de sortie.
        ...
```

`predict` ne voit jamais la sortie officielle. Le code plus long peut être découpé en modules du
même dossier ; les données dont l'algorithme a besoin y vont aussi.

**b. L'importer** dans `projection/algorithms/__init__.py`, pour qu'il soit lancé par défaut :

```python
from projection.algorithms.mon_algo import MonAlgo
```

**c. Écrire ses tests unitaires** dans le dossier (`projection/algorithms/mon_algo/test_mon_algo.py`) :
ils sont lancés par `uv run pytest`, sans toucher au corpus ni au réseau.

**d. Vérifier** que tout passe, puis l'évaluer (étape 2) :

```bash
uv run pre-commit run --all-files
uv run pytest
uv run python -m projection.eval.run mon_algo identity
```

Pour en faire l'algorithme de prod : une PR qui change `PRODUCTION = "mon_algo"` dans
`projection/algorithms/__init__.py`.

## 2. Itérer en local

```bash
uv run python -m scripts.eval_corpus download          # corpus dev, une fois
uv run python -m projection.eval.run mon_algo identity
```

- Seuls les algorithmes nommés tournent, sur `dev`. Sans nom, tous les algorithmes tournent.
- L'algorithme de prod (`PRODUCTION` dans `projection/algorithms/__init__.py`) est marqué
  `(prod)` dans le tableau. Pour s'y comparer, le nommer aussi.
- Le chiffre qui compte est celui des articles que le texte officiel modifie (« Articles with
  changes ») : sur les articles inchangés, recopier l'entrée suffit.
- `--json fichier` écrit tous les scores ; `--split test` n'est utile qu'en CI : `test` ne se
  télécharge pas en local.

Garder chaque essai, même moins bon : un essai = un commit poussé. Sur sa branche :

```bash
make push-algo algo=mon_algo m="gère les renvois au même alinéa"
```

- La commande évalue l'algorithme sur `dev`, puis committe et pousse son dossier. Si l'évaluation
  plante, rien n'est committé.
- Elle affiche ensuite toutes les versions de l'algorithme sur la branche, et l'écart avec la
  précédente. Les scores sont lus dans les messages de commit : un commit fait à la main n'en a pas.
- Un nouveau fichier du dossier doit être ajouté avant avec `git add`, sinon la commande s'arrête
  (sauf un `.md`, seulement signalé). Les autres fichiers modifiés de
  `projection/` (code partagé, import dans `__init__.py`) sont à committer soi-même avant.
- La PR s'ouvre une fois, à la main : `gh pr create --draft --fill`.

## En CI

Sur `main`, chaque push qui touche `projection/` évalue tous les algorithmes sur `dev` et `test` et
met à jour la référence `latest/.../main.jsonl` sur Hugging Face. Sur une PR, seuls les algorithmes
touchés (tous si du code partagé change) tournent : sur `dev` dès le brouillon, puis sur `dev` et
`test` une fois la PR prête pour relecture. À la fermeture ou au merge de la PR, sa branche est
retirée de `latest/` (l'historique par commit reste dans `scores/`). Les scores sont aussi dans le
résumé du job (onglet « Summary » du run), pas en commentaire de la PR.

## Annexe : les formats de `predict`

```python
def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]
```

Les types sont dans [`projection/eval/formats.py`](../projection/eval/formats.py). Les noms de
champs restent ceux des données.

### `entree` : les articles du texte d'entrée

Une liste de `CorpusArticle`, dans l'ordre du texte :

| Champ | Type | Contenu |
|---|---|---|
| `numero` | `str` | « PREMIER », « 2 », « 5 BIS », « UNIQUE » |
| `lignes` | `list[str]` | un alinéa par élément, en texte brut |
| `supprime` | `bool`, facultatif | l'article est supprimé : ses `lignes` sont alors ignorées |

```json
{"numero": "PREMIER",
 "lignes": ["Après le chapitre II du titre Ier du livre Ier du code du patrimoine, il est inséré un chapitre II bis ainsi rédigé :",
            "« Chapitre II bis"],
 "supprime": false}
```

### `amendements` : les amendements déposés sur l'entrée

Une liste de dictionnaires, un par amendement, **tous sorts confondus** : c'est à l'algorithme de
ne retenir que ceux qui s'appliquent. Champs de `tricoteuses.Amendement`, sans l'auteur :

| Champ | Contenu |
|---|---|
| `uid` | identifiant de l'amendement |
| `numero` | « CE11 », « 3 (Rect) » |
| `texte_ref` | le texte sur lequel il est déposé |
| `article_vise` | « ART. PREMIER », « APRÈS ART. PREMIER », « TITRE », ou `null` |
| `alinea` | l'alinéa visé, simple indice : il peut contredire le dispositif |
| `dispositif` | le texte de l'amendement, en HTML (un `<p>` par alinéa, entités encodées) |
| `sort` | « Adopté », « Rejeté », « Retiré », « Tombé », « Non soutenu », « Irrecevable », « Irrecevable 40 »… |
| `parent_uid` | pour un sous-amendement, l'amendement qu'il modifie, sinon `null` |
| `id_identique` | la série d'amendements identiques, votés ensemble, sinon `null` |
| `tri_amendement` | clé de tri dans l'ordre d'examen |
| `numero_ordre` | numéro d'ordre de dépôt |
| `date_sort` | date et heure de la décision (ISO, UTC) |

```json
{"uid": "AMANR5L17PO419604B0109P0D1N000004", "numero": "AC4",
 "texte_ref": "PIONANR5L17B0109", "article_vise": "APRÈS ART. PREMIER", "alinea": null,
 "dispositif": "<p style=\"text-align: justify;\">Dans un d&#x00E9;lai de douze mois …</p>",
 "sort": "Retiré", "parent_uid": null, "id_identique": null,
 "tri_amendement": "eaaa…ai", "numero_ordre": 4, "date_sort": "2026-11-24T16:43:31"}
```

### Ce que renvoie `predict` : les articles du texte de sortie

Une liste de `CorpusArticle`, au même format que `entree` : le texte tel que l'algorithme pense que
l'Assemblée l'a adopté.

- **Article inchangé** : le renvoyer tel quel (c'est ce que fait `identity` pour tous).
- **Article modifié** : même `numero`, nouvelles `lignes`.
- **Article supprimé** : le garder avec `"supprime": true`, ou ne pas le renvoyer : un article
  absent de la prédiction compte comme supprimé.
- **Article créé** (par un amendement « APRÈS ART. … ») : `numero` à `null` si on ne sait pas
  lequel il recevra, puisqu'il n'est fixé qu'à l'adoption. Il est alors apparié au texte officiel
  par son contenu (voir `scoring.score_step`) ; sans paire, il compte comme inventé.

Les numéros sont comparés après normalisation : « PREMIER » et « UNIQUE » valent « 1 ».
