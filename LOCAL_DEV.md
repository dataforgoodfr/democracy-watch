# Développer en local

Guide pas à pas : faire tourner le projet, lancer les tests, puis modifier le code.
`make help` liste toutes les commandes, groupées. Elles se lancent depuis la racine du dépôt
(ou `make -f ../../Makefile <cible>` depuis un sous-dossier).

## 1. Faire tourner le projet

### Prérequis

- [uv](https://docs.astral.sh/uv/) : installe Python 3.14 et les dépendances.
- GNU Make.

### Installer

```bash
make install            # uv sync : Python, .venv et dépendances
make setup              # prek et hooks git (voir « Hooks et formatage »)
```

## 2. Lancer les tests

```bash
make test       # pytest, sans base ni Meilisearch
make lint       # contrôles des hooks sur tout le dépôt
make check      # lint puis tests : à lancer avant chaque PR (la CI fait de même)
```

Ciblé : `uv run pytest tests/test_dev_setup.py -k help`.

Règles des tests :

- Ils ne touchent jamais la vraie base, Meilisearch ni le `.env` réel.

### Hooks et formatage

| Étape | Contenu | En cas d'échec |
| --- | --- | --- |
| pre-commit | fichiers (`pre-commit-hooks`), `detect-secrets`, `ty` | commit refusé |
| post-commit | `ruff check --fix`, `ruff format`, `sqruff fix` (`pipeline/sql/[0-9]*`), `prettier` (`frontend/`) sur les fichiers du commit | rien n'est bloqué |
| pre-push | `ruff`, `sqruff lint` puis `sqlfluff lint` (SQL), `ty`, `pytest`, prettier, oxlint, types, build et tests du front | push refusé |

Après un commit, les corrections restent **non commitées** : prek affiche alors `Failed`
(des fichiers ont changé) suivi de la commande `git commit` à lancer. Relire `git diff` avant.
Si un fichier du commit a aussi des modifications non indexées, la commande les inclurait :
vérifier le diff. Si prek annonce `Reverting the hook changes`, rien n'a été reformaté.
Rien n'est fait après un merge ni pendant un rebase. Sans `frontend/node_modules`, prettier
est ignoré après le commit, mais les contrôles du front bloquent un push qui touche
`frontend/`. Les contrôles pre-push ne tournent que si le push touche les fichiers concernés.

À la main : `uv run prek run --all-files --hook-stage pre-push`.

### Formatage à l'enregistrement

Réglages versionnés. Lancer `make install` d'abord (et `npm ci` dans `frontend/` pour prettier).

| Éditeur | À installer | Réglages |
| --- | --- | --- |
| VS Code, Cursor | extensions recommandées à l'ouverture (Ruff, sqruff, SQLFluff, Prettier) | `.vscode/` |
| Zed | extensions SQL, Sqruff et Vue | `.zed/settings.json` |
| JetBrains | plugins File Watchers et Prettier | `.idea/` |

## 3. Modifier le code

### Scanner une base Postgres

`sh backend/api/scripts/_extract_data_models_from_pg.sh` génère les modèles SQLAlchemy de la base de
`DATABASE_URL` (lue dans `.env`) dans `build/pg_scan/`, avec le groupe de dépendances `pg-scan`.

### Règles du dépôt

- Python ≥ 3.14 ; dépendances via `uv add`, jamais `pip install`.
- Commentaires et docstrings en français ; identifiants en anglais ; noms CLAIR inchangés.
- Tout nouveau comportement vient avec un test.
- Jamais d'écriture dans Postgres, la base DuckDB ni Meilisearch : ils sont partagés.
- Aucun secret, dump ou export dans git.
- Branche depuis `main`, PR de moins de 400 lignes : voir [CONTRIBUTING.md](CONTRIBUTING.md).
