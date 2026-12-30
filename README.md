# Democracy Watch

Outil Data For Good pour aider les chargés de plaidoyer associatifs à suivre le travail
parlementaire : textes, articles, amendements, groupes et votes.

Pour contribuer, lire [CONTRIBUTING.md](CONTRIBUTING.md). Pour faire tourner le projet,
lancer les tests et modifier le code : [LOCAL_DEV.md](LOCAL_DEV.md).

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/). Depuis la racine, sur macOS ou Linux avec Git et Make :

```bash
make setup                     # installe prek si nécessaire et active les hooks Git
uv sync                        # Python, venv et dépendances
uv run pytest                  # tests
```

## Connexion à la base

La base Postgres (copie du dump CLAIR) est partagée et hébergée. Copier `.env.example` en `.env`
(ignoré par git) et le compléter, puis lancer les scripts avec `uv run --env-file .env …`.

```python
from backend.utils.db import connect

with connect() as conn:  # lecture seule par défaut ; connect(read_only=False) pour écrire
    conn.execute("SELECT count(*) FROM public.amendements").fetchone()
```

Les données publiées par la pipeline sont dans le DuckLake : pour les lire, voir
[docs/ducklake/lecture.md](docs/ducklake/lecture.md).

## Logging

```python
from backend.utils.log import get_logger

log = get_logger(__name__)
log.info("%s amendements lus", count)
```

Messages sur stderr ; niveau réglable par `DW_LOG_LEVEL` (INFO par défaut).

## Évaluation

Compare les algorithmes de projection aux textes officiels du corpus.

```bash
uv run python -m scripts.eval_corpus download          # télécharge le corpus dev (une fois)
uv run python -m projection.eval.run                    # lance tous les algorithmes
uv run python -m projection.eval.run mon_algo identity  # seulement ceux nommés
```

Un algorithme est une sous-classe de `Algorithm` dans son propre dossier,
`projection/algorithms/<nom>/` (code, données et tests), importée dans
`projection/algorithms/__init__.py` ; l'évaluation refuse un algorithme défini dans un fichier
seul. L'algorithme de prod, le score à battre, est désigné par `PRODUCTION` dans ce même fichier :
pour s'y comparer, le nommer aussi. Une métrique est une sous-classe de `Metric` dans
`projection/eval/metrics/`. Le parcours complet est décrit dans
[docs/systeme-eval.md](docs/systeme-eval.md).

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

En CI, `main` évalue tous les algorithmes sur `dev` et `test`. Sur une PR, seuls les algorithmes
touchés sont évalués : sur `dev` dès le brouillon, puis sur `dev` et `test` une fois la PR prête
pour relecture. Les scores sont dans le résumé du job et publiés sur Hugging Face (`latest/` garde
`main` + les PR ouvertes ; `scores/` garde l'historique par commit).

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

Les hooks de `.pre-commit-config.yaml` tournent via `prek` :

- **Commit** : hygiène des fichiers, detect-secrets, ty.
- **Après le commit** : reformatage des fichiers du commit, laissé non commité.
- **Push** : ruff, sqruff puis sqlfluff (SQL), ty, pytest, et tous les contrôles du frontend, sans correction.

```bash
uv run prek run --all-files                         # étape commit
uv run prek run --all-files --hook-stage pre-push   # étape push
```

Détails et formatage à l'enregistrement : [LOCAL_DEV.md](LOCAL_DEV.md#hooks-et-formatage).
