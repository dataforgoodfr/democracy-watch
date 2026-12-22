# Développer en local

Guide pas à pas : faire tourner le projet, lancer les tests, puis modifier le code.
`make help` liste toutes les commandes, groupées. Elles se lancent depuis la racine du dépôt
(ou `make -f ../../Makefile <cible>` depuis un sous-dossier).

## 1. Faire tourner le projet

### Prérequis

- [uv](https://docs.astral.sh/uv/) : installe Python 3.14 et les dépendances.
- GNU Make et `curl`.
- Pour les étapes Docker uniquement : Docker démarré et `docker-compose`
  (avec le plugin Docker, ajouter `COMPOSE="docker compose"` à chaque commande `make`).

### Installer

```bash
make install            # uv sync (Python, .venv) puis install-front (npm ci, nuxt prepare)
make setup              # prek et hooks git (voir « Hooks et formatage »)
```

Le frontend demande Node 26+ (npm ; bun et pnpm ne sont pas pris en charge). Sans npm, l'étape
est ignorée avec un message. `make install-front` la relance seule. Le téléchargement de chromium
(tests e2e playwright) est demandé en fin d'installation, sans réponse il est ignoré ;
`make install-front ARGS=--yes` (ou `DW_INSTALL_CHROMIUM=1`) l'accepte d'office.

### Configurer le `.env`

```bash
cp .env.example .env
```

Puis compléter `.env` (ignoré par git, ne jamais le committer) :

| Variable | Rôle |
| --- | --- |
| `DATA_PATH` | Base DuckDB de l'API (modèle V3) : fichier local ou `s3://…` (demander l'accès à un lead) |
| `DUCKLAKE_DATA_PATH`, `DUCKLAKE_PG_*` | Sans `DATA_PATH`, l'API lit le lac en lecture seule ([lecture.md](docs/ducklake/lecture.md)) |
| `S3_ENDPOINT`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_ACCESS_SECRET_KEY` | Bucket S3 privé ; vides pour une lecture anonyme |
| `PGHOST`…`PGPASSWORD`, `DATABASE_URL` | Base Postgres partagée, hors API (scripts, notebooks) |
| `API_PASSWORD` | Mot de passe partagé de l'API v0 ; sans lui, `/api/v0/*` répond `503` |

Les commandes `make` passent le `.env` à `uv run --env-file`, qui résout les références
comme `$PGUSER` dans `DATABASE_URL`. Sans `.env`, elles échouent avec
`No environment file found`.

### Vérifier les connexions

```bash
make check-connections
```

Lecture seule : ouverture de `DATA_PATH` (ou du lac) et décompte des dossiers (provider par
défaut, sinon `clair`). Le service affiche
`OK` ou `ÉCHEC` avec la cause ; la commande échoue si la source est inaccessible. Aucun secret
n'est affiché.

### Lancer l'API : deux façons

**A. En local, sans Docker** (le plus rapide pour coder) :

```bash
make dev        # http://127.0.0.1:8000/docs, rechargement à chaque modification
make health     # dans un autre terminal : {"status":"ok"}
```

En mode lac, `make dev` et `make check-connections` ouvrent eux-mêmes le tunnel
`kubectl port-forward` vers le Postgres (port 15432) s'il n'est pas déjà ouvert, le relancent
s'il tombe et le referment à la fin. Il faut seulement `kubectl` configuré
([lecture.md](docs/ducklake/lecture.md)).

**B. Tout dans Docker** :

```bash
make docker-up          # construit et démarre ; propose ensuite d'arrêter (réponse o)
make docker-logs        # suivre les journaux
make docker-down        # arrêter, sans supprimer les volumes
```

API : <http://127.0.0.1:8000/docs>.
Ne pas lancer `make dev` en même temps (même port 8000).

### En cas de problème

- **Port occupé** : `dev` et `docker-up` vérifient d'abord les ports et
  proposent d'arrêter le processus ou le conteneur qui les occupe.
- **`503` sur `/api/v0/*`** : `API_PASSWORD` ou `DATA_PATH` (ou `DUCKLAKE_DATA_PATH`) manquant ou
  source injoignable ; lancer `make check-connections`.
- **`Connection refused` sur le port 15432** : le tunnel n'a pas pu s'ouvrir ou est tombé.
  Vérifier `kubectl get pods` (contexte `d4g-projects`, namespace `projet-democracy-watch`),
  puis relancer `make dev`. Un `kubectl port-forward` lancé à la main sur 15432 est réutilisé.
- **`401`** : ajouter l'en-tête `Authorization: Bearer <API_PASSWORD>`.
- **Avertissement `VIRTUAL_ENV … does not match`** : un autre venv est activé dans le shell ;
  sans gravité, uv utilise `.venv`. `deactivate` le fait disparaître.
- **Configuration Compose** : `make docker-check` la valide sans afficher les secrets.

## 2. Lancer les tests

```bash
make test       # pytest, sans base ni service externe
make lint       # contrôles des hooks sur tout le dépôt
make check      # lint puis tests : à lancer avant chaque PR (la CI fait de même)
```

Ciblé : `uv run pytest backend/api/tests/test_legislatif.py -k pagination`.

Règles des tests :

- Ils ne touchent jamais la vraie base ni le `.env` réel.
- Données : base DuckDB au schéma généré `app/model_schema.sql`, remplie par `backend/api/tests/seed.sql`
  (fixture `database` de `backend/api/tests/conftest.py`).
- Tests de l'API dans `backend/api/tests/`, outillage commun et scripts dans `tests/`.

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

### Où se trouve quoi

| Chemin | Contenu |
| --- | --- |
| `backend/api/app/main.py` | Application FastAPI, branchement des routeurs sous `/api/v0` |
| `backend/api/app/<domaine>/` | `router.py` (HTTP), `adapter.py` (SQL), `schemas.py` (réponses) |
| `backend/api/app/core/` | Configuration, accès DuckDB, erreurs, authentification |
| `pipeline/sql/20_model/legal/` | Modèle des données lues par l'API (blocs `NN_*.sql`, compilés par `pipeline/scripts/compile_model.sh`) |
| `backend/api/scripts/` | Scripts appelés par le Makefile |
| `backend/utils/` | Connexion Postgres (`db.py`) et logging (`log.py`) partagés |

Flux d'une requête : routeur, puis adaptateur, puis curseur DuckDB en lecture seule.
Seul l'adaptateur connaît les noms de colonnes du modèle ; il les traduit en champs publics.

### Ajouter un endpoint

1. Décrire la réponse dans `<domaine>/schemas.py`.
2. Écrire la requête SQL dans `<domaine>/adapter.py`, d'après le modèle compilé (`pipeline/sql/20_model/legal`).
3. Exposer la route dans `<domaine>/router.py` ; un nouveau domaine se branche dans
   `main.py`.
4. Ajouter le test sur la base synthétique (compléter `seed.sql` au besoin), puis `make check`.

Conventions de réponse, pagination et erreurs : [backend/api/README.md](backend/api/README.md).

### Règles du dépôt

- Python ≥ 3.14 ; dépendances via `uv add`, jamais `pip install`.
- Commentaires et docstrings en français ; identifiants en anglais ; noms CLAIR inchangés.
- Tout nouveau comportement vient avec un test.
- Jamais d'écriture dans Postgres ou la base DuckDB : elles sont partagées.
- Aucun secret, dump ou export dans git.
- Branche depuis `main`, PR de moins de 400 lignes : voir [CONTRIBUTING.md](CONTRIBUTING.md).
