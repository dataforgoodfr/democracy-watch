# Democracy Watch API

Guide pas à pas (installation, `.env`, lancement, tests) : [LOCAL_DEV.md](../../LOCAL_DEV.md).

## Démarrage (depuis la racine du dépôt)

- Installer : `uv sync`.
- Définir `API_PASSWORD` et une source de données dans l'environnement ou le `.env` local non suivi :
  - mode fichier (dev) : `DATA_PATH`, base DuckDB au modèle de la pipeline (`pipeline/sql/20_model/legal`,
    compilé par `pipeline/scripts/compile_model.sh`), chemin local ou `s3://bucket/clair.duckdb`.
    Ce fichier ne porte que CLAIR : `tricoteuses` y est vide, d'où un repli sur `clair` ;
  - mode lac (`DATA_PATH` vide) : `DUCKLAKE_DATA_PATH`, `DUCKLAKE_PG_*` et `S3_*`
    (voir `.env.example` et [docs/ducklake/lecture.md](../../docs/ducklake/lecture.md)).
- Le lac est attaché en lecture seule. Au démarrage, l'API crée un schéma de vues en mémoire par
  provider (`clair` -> `lake.dw_clair`, `tricoteuses` -> `lake.dw_canutes`), servi tel quel :
  aucun repli au démarrage. Un schéma `lake.dw_clair`
  absent ou périmé arrête le démarrage (republier avec `--full-refresh` ; pour un lac antérieur aux
  colonnes `code_*`, supprimer le schéma puis recharger, voir
  [pipeline/README.md](../../pipeline/README.md)) ; côté `tricoteuses`, la table en cause reste
  vide (modèle), avec un avertissement dans les logs quand elle est périmée.
  Une table publiée après le démarrage demande un redémarrage.
- Repli par requête : sans `source_provider` (défaut `tricoteuses`), l'API ouvre aussi un curseur
  sur `clair`. Un détail absent de `tricoteuses` est relu sur `clair` avec le même code public ;
  une liste vide (total 0, toute page, `shape` full/ids/count) est rejouée sur `clair`.
  Un `source_provider` explicite (`clair` ou `tricoteuses`) ne se replie jamais.
  `/organes/types` n'a pas de repli. Les id internes ne sont pas partagés entre providers : seuls
  les `code_*` passent de l'un à l'autre, et rien n'est jamais joint entre providers. Une liste non
  filtrée n'affiche que `tricoteuses` dès qu'elle a une ligne : les objets propres à `clair` restent
  accessibles par leur code, sans être listés. Pour lister tout ce que `clair` contient :
  `?source_provider=clair`.

```text
GET /…?source_provider=X                (défaut : tricoteuses)
   │  get_db → USE memory.X ; sans X : curseur de repli sur memory.clair
   ▼
 memory.clair ──► lake.dw_clair          memory.tricoteuses ──► lake.dw_canutes
   │
   ▼  sans X seulement : détail introuvable ou liste vide chez tricoteuses
 même code / même requête rejoués sur memory.clair

au démarrage :  lake.dw_canutes ──► memory.tricoteuses
                lake.dw_clair   ──► memory.clair     (obligatoire : sinon refus)
                lake.dw_canutes absente/périmée ──► table vide du modèle (+ warning)
                DATA_PATH (fichier, CLAIR seul) ──► lake.main = dw_clair
```

- Démarrer : `uv run uvicorn backend.api.app.main:app --reload`.
- Tester : `uv run pytest` (inclut les tests API).
- Contrat généré : `/openapi.json` (OpenAPI 3.1) ; interface : `/docs`. Export sans serveur :
  `uv run python -m backend.api.scripts.export_openapi > openapi.json`.
- Image : `docker build -f backend/api/Dockerfile .` depuis la racine du dépôt.

## Docker et Make

Prérequis : Docker démarré, Compose, `uv`, Make et `curl`. Depuis la racine :

```sh
make install
make docker-up
```

- API : <http://127.0.0.1:8000/docs>.
- `make dev` (et `make check-connections`) ouvre seul le tunnel `kubectl port-forward svc/base-rw 15432:5432`
  en dev local : `DATA_PATH` vide, hôte du catalogue local, port fermé. Le tunnel est relancé
  s'il tombe et refermé à l'arrêt ; un tunnel déjà ouvert est réutilisé. Déployée, l'API est dans
  le cluster : le script ne fait rien.
- `make dev` et `make docker-up` vérifient d'abord leur port (8000).
  Port occupé : le script propose d'arrêter le conteneur Docker ou le processus (réponse `o`).
  Les conteneurs déjà lancés par ce Compose sont laissés à `up` ; hors terminal, rien n'est
  arrêté et la commande échoue.
- Une fois le serveur lancé, ces commandes proposent de l'arrêter (réponse `o`). Sinon,
  `make dev` reste attaché (Ctrl+C l'arrête) et les conteneurs continuent de tourner.
  Hors terminal, rien n'est demandé.
- Les chemins sont ancrés à l'emplacement du Makefile, pas au répertoire courant.
  Depuis `backend/api`, utiliser `make -f ../../Makefile docker-up`.
- Le contexte de construction Docker est la racine du dépôt : `pyproject.toml`, `uv.lock`,
  `backend/utils/` et `backend/` doivent tous être disponibles. Ne pas construire avec
  `backend/api` comme contexte (`docker build .` depuis ce répertoire).
- Le Makefile utilise `docker-compose` par défaut. Avec le plugin Docker :
  `make COMPOSE="docker compose" docker-up` (même option pour les autres commandes Docker).
- `make dev` démarre l'API hors Docker ; ne pas l'utiliser en même temps que `docker-up`
  sur le même port. `make test` lance pytest, sans pré-commit ni services partagés.
- `make check-connections` vérifie, en lecture seule, l'accès aux données configuré
  dans `.env` (dossiers du provider par défaut, sinon de `clair`).
- `make health`, `make docker-logs`, `make docker-check` et `make docker-down` permettent
  de vérifier la vivacité, suivre les logs, valider Compose sans afficher les secrets et arrêter
  les conteneurs sans supprimer les volumes. `make help` liste les commandes.
- L'API lit `DATA_PATH` du `.env` racine. Dans Docker, `backend/source_data/` est monté en
  lecture seule au même chemin relatif. Keycloak reste optionnel (profil Compose `sso`).

Pour essayer les endpoints directement, utiliser `/docs` et son bouton **Authorize**.

## Authentification et ressources

Toutes les routes `/api/v0` exigent `Authorization: Bearer <mot-de-passe>`.

Le secret partagé est comparé en temps constant, sans fournir d'identité individuelle.
`/health` est public et mesure seulement la vivacité, pas la disponibilité des données.
Utiliser un secret aléatoire, HTTPS hors développement et masquer Authorization dans les logs.
Ne jamais placer de secret dans une URL, un exemple réel ou un fichier suivi.
Le SSO et les autorisations individuelles restent prévus pour v1

`create_app(Settings(...))` permet d'isoler la configuration. Le lifespan ouvre la base
(`core/database.py`) dans un thread : connexion DuckDB en mémoire, secret S3 éventuel, puis
`ATTACH … (READ_ONLY)` de `DATA_PATH` et verrouillage de la configuration. Chaque requête
reçoit son propre curseur (`Db`), placé dans la base attachée et fermé après la réponse ; les
routes sont synchrones et tournent dans le pool de threads de FastAPI. Une erreur d'accès aux
données (fichier, S3 ou catalogue DuckLake indisponible) donne `503`. Sans `DATA_PATH`, les routes de données répondent
`503` ; `/health` reste disponible.

## Ressources disponibles

Toutes les routes ci-dessous sont des `GET`, préfixées par `/api/v0` et authentifiées.
Chaque collection accepte `limit` et `offset` ; chaque détail absent répond `404`.

Deux hiérarchies, du haut vers le bas : **dossier → texte → article → amendement** et
**organe → groupe politique → personne** (les types d'organes sont un référentiel à part).
Une liste se filtre par le niveau juste au-dessus (facultatif) ; les niveaux plus hauts sont
obligatoires (`422` s'ils manquent). Un filtre sans correspondance donne une collection vide.

| Liste | Obligatoires | Facultatifs | Détail |
| --- | --- | --- | --- |
| `/dossiers` | — | — | `/dossiers/{code_dossier}` |
| `/textes` | — | `code_dossier` | `/textes/{code_texte}` |
| `/articles` | `code_dossier` | `code_texte` | `/articles/{code_article}` |
| `/amendements` | `code_dossier`, `code_texte` | `code_article` | `/amendements/{code_amendement}` |
| `/organes/types` | — | — | — |
| `/organes` | — | `type` | `/organes/{code_organe}` |
| `/groupes_politiques` | — | `code_organe`, `current` | `/groupes_politiques/{code_groupe}` |
| `/personnes` | `code_organe` | `code_groupe`, `current` | `/personnes/{code_personne}` |

- Les champs `code_*` (`code_dossier`, `code_texte`, `code_amendement`, `code_organe`…) portent
  l'identifiant source (`DLR…`, `PRJL…`, `AMAN…`, `PO…`), jamais l'id interne : le
  pipeline renumérote les id à chaque reconstruction. Personne : son slug. Article (sans
  identifiant source) : `<code_texte>-<ordre_place>`. Les paramètres de chemin et de requête
  portent les mêmes noms (`{code_dossier}`, `code_texte`…).
- Rangs : `Texte.ordre_textes` (rang du texte dans son dossier) et `Article.ordre_articles`
  (rang dans le document).
- Chaque objet porte une référence courte de ses parents (`DossierRef`, `TexteRef`,
  `ArticleRef`, `OrganeRef`, `GroupePolitiqueRef`, `PersonneRef`). `GroupePolitique` étend
  `Organe` (sous-type, comme dans le modèle).
- Groupes et personnes d'un organe : `current=true` (défaut) ne garde que les mandats en
  cours ; `current=false`, les mandats dont les périodes dans l'organe et le groupe se
  chevauchent.
- Les champs nullable restent présents avec `null` ; dates ISO 8601. Schémas détaillés :
  `/docs` et `/openapi.json`.

## Accès aux sources et modèles

Flux : routeur → adaptateur de la fonctionnalité → curseur DuckDB en lecture seule.
Chaque adaptateur écrit son SQL paramétré (`$nom`) et traduit les colonnes du modèle V3 en
champs publics ; les routeurs ne manipulent aucun nom de colonne. Les références vers un autre
niveau sont des `STRUCT` construits par l'adaptateur propriétaire de la table (`ref()`),
désérialisés directement par Pydantic. Les libellés viennent des macros du modèle
(`libelle_procedure`, `libelle_type_organe`, `famille_du_type`). Aucune date de naissance,
coordonnée ni donnée d'import n'est exposée.

## Conventions de réponse et de pagination

- JSON, noms `snake_case`. Un objet simple est retourné directement, sans enveloppe `data`.
- Une collection suit toujours `{items, limit, offset, has_more}` ; pas de total implicite.
- `limit=20`, entre 1 et 100 ; `offset=0`, entre 0 et 10000. Paramètres invalides : `422`.
- Ordre stable : dossiers du plus récent au plus ancien ; textes dans l'ordre de la navette ;
  articles dans l'ordre du document ; amendements par numéro d'ordre ; personnes par nom.
- Lire `limit + 1` lignes puis retirer la ligne de contrôle pour calculer `has_more`.
- Pour avancer : `offset + limit` tant que `has_more` est vrai, dans la borne autorisée.
  Une pagination profonde nécessitera des filtres ou un curseur, pas une hausse sans limite.
- L'ordre est déterministe, mais la pagination offset ne fige pas les données entre requêtes.
- Les colonnes d'entrepôt (`created_at`, `import_id`, `source_hash`) restent internes.

`app/schemas.py` ne contient que la pagination partagée ; les réponses métier sont définies
par fonctionnalité (`articles/schemas.py`, `dossiers/schemas.py`, etc.). Le modèle V3 décrit
le stockage, pas le contrat HTTP : ne pas créer un schéma API pour chaque table.

`app/model_types.py` (généré, ne pas modifier) porte les types du modèle : un `StrEnum` par
ENUM et un type `<Table>Row` par table. `app/model_schema.sql` (généré aussi) porte les types, macros
et tables rejoués au démarrage : l'API n'a pas besoin de `pipeline/`. Le SQL de la pipeline en est la
seule source ; après une modification du modèle, lancer `make model-types` (générateur
`scripts/generate_model_types.py` ; son test échoue si un fichier est périmé). Les `schemas.py`
reprennent ces `StrEnum` quand un champ a le même sens.

## Conventions d'erreur et évolution

Toutes les erreurs utilisent RFC 9457 et `Content-Type: application/problem+json` :
`{type, title, status, detail, instance}`. `type=about:blank` utilise le titre HTTP standard.
`instance` contient uniquement le chemin ; les erreurs ne renvoient ni saisie brute, ni SQL,
ni détails de connexion. Les erreurs de validation indiquent les champs à corriger.

| Code | Sens |
| --- | --- |
| 401 | Identifiants absents ou invalides ; en-tête `WWW-Authenticate: Bearer` |
| 404 | Route ou ressource individuelle introuvable ; pas une collection vide |
| 422 | Paramètres invalides |
| 500 | Erreur interne inattendue ; message générique |
| 501 | Fonctionnalité pas encore implémentée |
| 503 | Accès ou DB non configuré, indisponible ou délai dépassé |

L'API reste en v0 : retrait des données fictives et nouveaux champs d'article sont des
changements de contrat. Fixer le contrat avant v1 ; ensuite versionner toute rupture et
annoncer une période de migration. Les futurs endpoints reprennent ce flux sans service ou
interface générique supplémentaire tant qu'il n'y a pas de logique qui le justifie.

## Tests et mocks

Les mocks restent sous `tests/`, pas dans les adaptateurs applicatifs. Les tests de données
(`test_legislatif.py`, `test_acteurs.py`) traversent les vrais routeurs et adaptateurs sur une
base DuckDB au schéma généré `app/model_schema.sql` (types, macros et tables, sans contraintes) remplie
par `tests/seed.sql`, données synthétiques branchées par `monkeypatch`. Aucun test ne lit la
vraie base ni Keycloak. Une fabrique
d'application et un lifespan complet isolent chaque test ; ne jamais charger le `.env` réel.
