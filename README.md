# Democracy Watch

Outil Data For Good pour aider les chargés de plaidoyer associatifs à suivre le travail
parlementaire : textes, articles, amendements, groupes et votes.

Pour contribuer, lire [CONTRIBUTING.md](CONTRIBUTING.md).

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/).

```bash
uv sync                        # Python, venv et dépendances
uv run pre-commit install      # lance les vérifications à chaque commit
uv run pytest                  # tests
```

## Connexion à la base

La base Postgres (copie du dump CLAIR) est partagée et hébergée. Copier `.env.example` en `.env`
(ignoré par git) et le compléter, puis lancer les scripts avec `uv run --env-file .env …`.

```python
from democracy_watch.db import connect

with connect() as conn:  # lecture seule par défaut ; connect(read_only=False) pour écrire
    conn.execute("SELECT count(*) FROM public.amendements").fetchone()
```

## Logging

```python
from democracy_watch.log import get_logger

log = get_logger(__name__)
log.info("%s amendements lus", count)
```

Messages sur stderr ; niveau réglable par `DW_LOG_LEVEL` (INFO par défaut).

## Évaluation

Compare les algorithmes de projection aux textes officiels du corpus.

```bash
uv run python -m scripts.eval_corpus download   # télécharge le corpus dev (une fois)
uv run python -m projection.eval.run             # lance tous les algorithmes
uv run python -m projection.eval.run identity    # seulement ceux nommés
```

Un algorithme est une sous-classe de `Algorithm` dans `projection/algorithms/`,
une métrique une sous-classe de `Metric` dans `projection/eval/metrics/` : un fichier chacun,
importé dans le `__init__.py` du dossier. Un algorithme de plusieurs fichiers a son propre dossier
(`projection/algorithms/mon_algo/`), avec tout son code et ses données : seuls ce dossier et le
code commun décident s'il doit être réévalué. Le code partagé entre algorithmes va dans
`projection/algorithms/commun/`.

Les articles continuent d'évoluer, donc avoir un corpus figé à partir de l'API Tricoteuses n'est
pas possible. On publie donc le corpus entier sur Hugging Face
([DataForGood/democracy-watch-projection-eval-corpus](https://huggingface.co/datasets/DataForGood/democracy-watch-projection-eval-corpus)),
un dossier par corpus (`an_premiere_lecture/`), une version par commit, étiquetée par le nom du
corpus, sa date et le début de sa version (`an_premiere_lecture-2026-12-01-4ded04fc`). Ensuite
c'est le manifeste déclaré dans le projet GitHub qui choisit la version du corpus utilisée pour
les évaluations en CI.

Le corpus est publié en deux fichiers, `dev.jsonl` et `test.jsonl`, chacun avec son empreinte dans
le manifeste. En local, on ne télécharge que `dev` : `test` ne sert qu'à la comparaison finale, en
CI (`download --split test`).

En CI, chaque PR qui touche `projection/` est évaluée sur `dev` à chaque push tant qu'elle est en
brouillon, puis sur `dev` et `test` à chaque push une fois prête pour relecture. Les scores sont
commentés sur la PR.

À chaque merge sur `main` qui touche l'évaluation, la CI calcule la référence de `main` (les
scores de chaque algorithme sur `dev` et `test`, et ses prédictions) et la publie sur Hugging Face
([DataForGood/democracy-watch-projection-eval-results](https://huggingface.co/datasets/DataForGood/democracy-watch-projection-eval-results)),
avec un leaderboard (`leaderboard/<corpus>.jsonl`). Seuls les algorithmes dont le code a changé
sont relancés (`scripts/eval_all.py`).

Pour apparaître dans le leaderboard avant le merge, un développeur publie les scores `dev` de son
algorithme depuis son poste, comme soumission non officielle (avec la branche et le commit). Il
faut pouvoir écrire dans le dataset des résultats (rôle `write` dans l'organisation Hugging Face).
Les scores `test` ne sont publiés que par la CI.

```bash
uv run python -m projection.eval.run mon_algo --publish
```

### Publier une nouvelle version du corpus

Les scores d'une version du corpus ne se comparent pas à ceux d'une autre.

Le corpus est publié dans le dépôt Hugging Face `DataForGood/democracy-watch-projection-eval-corpus` :
il faut un compte qui peut y écrire (rôle `write` dans l'organisation), et `gh` connecté à GitHub. À lancer depuis `main`, sans modification
locale :

```bash
uv run python -m scripts.eval_corpus update
```

La commande reconstruit le corpus, le publie, puis ouvre une PR avec le nouveau manifeste. La
nouvelle version n'est utilisée qu'une fois cette PR mergée ; les PR ouvertes passent dessus à
leur push suivant.

## Vérifications

`pre-commit` tourne à chaque commit et en CI : ruff (lint et format), ty (types),
detect-secrets, et des contrôles d'hygiène (gros fichiers, clés privées, commit sur `main`…).

```bash
uv run pre-commit run --all-files
```
