# Système d'évaluation de la projection

L'évaluation mesure à quel point un algorithme de projection devine le texte officiel. On lui
donne le texte d'entrée d'une étape et les amendements déposés dessus ; on compare sa prédiction,
article par article, au texte que l'Assemblée a réellement produit. L'algorithme ne voit jamais
la sortie officielle.

Le corpus est décrit dans [creation-corpus-eval.md](creation-corpus-eval.md).

## Les pièces

| Fichier | Rôle |
|---|---|
| [`projection/eval/run.py`](../projection/eval/run.py) | Évaluer : la commande du terminal, et le calcul des résultats de tous les algorithmes pour la CI |
| [`scripts/eval_all.py`](../scripts/eval_all.py) | Publier sur Hugging Face : les résultats de `main`, le leaderboard, les soumissions |
| [`scripts/eval_corpus.py`](../scripts/eval_corpus.py) | Télécharger ou publier le corpus |
| [`projection/algorithms/`](../projection/algorithms/) | Les algorithmes : un fichier, ou un dossier par algorithme |
| [`projection/eval/metrics/`](../projection/eval/metrics/) | Les métriques et le calcul des scores |
| [`.github/workflows/eval-all.yml`](../.github/workflows/eval-all.yml) | La CI de `main` : calcule et publie les résultats |

Sur Hugging Face :

- [`DataForGood/democracy-watch-projection-eval-corpus`](https://huggingface.co/datasets/DataForGood/democracy-watch-projection-eval-corpus) : le corpus ;
- [`DataForGood/democracy-watch-projection-eval-results`](https://huggingface.co/datasets/DataForGood/democracy-watch-projection-eval-results) : les résultats et le leaderboard.

## Flux en local

```
uv run python -m projection.eval.run [noms] [--split dev|test] [--json fichier] [--publish]

 main ─► garde-fou --publish (des noms, et le split dev)
   │
   ├─► select(noms) ─────────────► [identity, …]           (identity toujours en tête)
   ├─► load_steps(split) ────────► étapes de dev.jsonl / test.jsonl, hors textes budgétaires
   ├─► evaluate(algo, étapes) ═══► predict : l'algorithme ne voit que entrée + amendements
   │                               └► score ─► score_step (une ligne par article)
   │                                          └► summarize (changed / all / unchanged)
   ├─► table(résultats) ─────────► tableau du terminal (3 scores, « changed » en premier)
   ├─► --json ───────────────────► tous les scores dans un fichier
   └─► --publish ────────────────► eval_all.submit ─► onglet « soumissions » (dev)
```

1. `select` choisit les algorithmes demandés, ou tous ; `identity` (recopier l'entrée) est
   toujours lancé : c'est le score à battre.
2. `load_steps` lit le fichier du split. En local, seul `dev.jsonl` est téléchargé.
3. `evaluate` fait prédire l'algorithme sur chaque étape (`predict`), puis note les prédictions
   (`score`) : chaque article est comparé au texte officiel, puis les scores sont moyennés sur
   trois sous-ensembles d'articles. **`changed`** (les articles que le texte officiel modifie)
   est le chiffre qui compte : sur les articles inchangés, recopier l'entrée suffit.
4. `table` affiche `identical`, `presence` et le F1 de `words`, par sous-ensemble.
5. `--publish` envoie les scores `dev` des algorithmes nommés dans l'onglet « soumissions » du
   leaderboard, avec la branche et le commit (`-dirty` si le code n'est pas commité). Jamais de
   score `test` : il n'est publié que par la CI.

## Flux en CI de `main`

```
scripts/eval_all.py publish   (à chaque merge sur main qui touche l'évaluation)

 download dev + test, derniers résultats (scores/main.json)
   └─► evaluate_all(résultats précédents, tous les algos, étapes, commit, version du corpus)
         pour chaque algorithme :
           fingerprint = SHA-256 de algorithm_files (son fichier ou son dossier)
                         + SHARED (base, formats, metrics/, commun/)
           même empreinte et même corpus ? ─ oui ─► recopié, avec son ancien commit
                                            └ non ─► predict + score sur dev et test
         ─► résultats + prédictions des algorithmes relancés
   └─► leaderboard(résultats) ─► onglet « officiel » (dev et test)
   └─► publié en un commit Hugging Face
```

Sur Hugging Face, dans le dataset des résultats :

```
resultats/<version du corpus>/scores/<commit>.json   les résultats de ce commit de main
resultats/<version du corpus>/scores/main.json       les derniers résultats
resultats/<version du corpus>/predictions/<algorithme>/<empreinte>/<split>.jsonl
leaderboard/<corpus>.jsonl                           onglet « officiel »
soumissions/<corpus>/<algorithme>/<empreinte>.jsonl  onglet « soumissions »
```

## Ce qui est recalculé

L'empreinte d'un algorithme décide s'il est relancé. Elle couvre :

- **son fichier** (`projection/algorithms/identity.py`), ou **tout son dossier**, code et données
  (`projection/algorithms/mon_algo/`) ;
- **le code commun** : `projection/algorithms/base.py`, `projection/eval/formats.py`,
  `projection/eval/metrics/` et `projection/algorithms/commun/`.

| Ce qui change | Ce qui est relancé |
|---|---|
| le fichier ou le dossier d'un algorithme | cet algorithme |
| une métrique, la classe de base, les formats, `commun/` | tous les algorithmes |
| la version du corpus | tous les algorithmes |
| du code hors de ces fichiers | rien : d'où la règle ci-dessous |

**Règle** : tout ce qui appartient à un algorithme est dans son fichier ou son dossier ; le code
partagé entre algorithmes va dans `projection/algorithms/commun/`.

## Ce qu'il faut retenir

1. **Un seul calcul de scores** (`predict` puis `score`) sert au terminal, à la CI de `main` et
   aux soumissions : les chiffres sont les mêmes partout.
2. **L'empreinte** décide de ce qui est recalculé.
3. **`run.py` ne parle pas à Hugging Face** : le réseau est dans `scripts/eval_all.py`, importé
   seulement pour `--publish`.
