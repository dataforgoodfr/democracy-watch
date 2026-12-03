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
| [`.github/workflows/eval.yml`](../.github/workflows/eval.yml) | La CI des PR prêtes pour relecture |

## 1. Écrire un algorithme

- Créer le dossier `projection/algorithms/mon_algo/`, au nom de l'algorithme, avec tout ce qui
  lui appartient : code, données, tests unitaires.
- Y définir une sous-classe de `Algorithm` avec `name = "mon_algo"` et `predict`, et l'importer
  dans `projection/algorithms/__init__.py`.
- Un algorithme défini dans un fichier seul est refusé par l'évaluation.
- Pour améliorer un algorithme existant : modifier son dossier.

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

## En CI

Les PR en brouillon ne sont pas évaluées. Une fois la PR prête pour relecture, chaque push qui
touche `projection/` lance `run.py` sur `dev` et sur `test`. Les scores sont dans le résumé du job
(onglet « Summary » du run), pas en commentaire de la PR.
