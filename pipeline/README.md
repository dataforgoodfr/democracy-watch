# Pipeline de chargement DuckLake

Le modèle (`sql/20_model/legal`) et l'adaptateur CLAIR (`sql/30_adapters/clair/NN_*.sql`, exécutés dans l'ordre) sont réels. L'adaptateur tricoteuses reste un stub (`stub.sql`). La publication : voir « Publication ».

## Arborescence

```
pipeline/
├── run.py              orchestration : une connexion DuckDB par source
├── compile.py          compile des blocs NN_*.sql (partagé avec les tests)
├── scripts/            compile_model.sh
├── build/              SQL compilé, par exécution (ignoré par git)
├── prune.py            purge des anciens lots publics
├── changed_sources.py  sources à rejouer en CI
├── .env.example        variables (copier en .env, ignoré par git)
├── sql/
│   ├── 00_setup/       une fois, à l'installation (rôle lecteur : trace, non exécuté)
│   ├── 10_session/     extensions, secret S3
│   ├── 20_model/       modèle, appliqué à staging.<source>
│   ├── 30_adapters/<a>/  un dossier par source (canutes -> tricoteuses)
│   ├── 40_checks/      common/ : contrôles de toutes les sources
│   └── 50_commit/      10_ducklake · 20_public · 30_search (vide)
├── tests/
└── .staging/           bases de staging (créé par run.py, ignoré par git)
```

## Première installation

1. `cp pipeline/.env.example pipeline/.env`, puis adapter les variables. Le lac et son S3 se règlent par `DUCKLAKE_*` et `S3_*`, comme pour l'API.
   Un `pipeline/.env` antérieur est à renommer : `DW_LAKE_*` devient `DUCKLAKE_*` (`DW_LAKE_PG_DB` : `DUCKLAKE_PG_DATABASE`), `DW_S3_*` devient `S3_*` (`DW_S3_KEY_ID` : `S3_ACCESS_KEY_ID`, `DW_S3_SECRET` : `S3_ACCESS_SECRET_KEY`). Les anciens noms sont ignorés sans message.
2. Mot de passe Postgres dans `~/.pgpass`, jamais dans `.env`.
3. Créer la base du catalogue, une fois : `psql -f pipeline/sql/00_setup/10_catalog_pg.sql` (crée `dw_lake`).
4. Canutes : déposer dans `DW_SOURCE_CANUTES_PATH` un fichier `dossiers.parquet` avec les colonnes `uid` (format du modèle, ex. `DLR5L17N52725`) et `titre`. CLAIR : pas de fichier, voir « Contrat `lake.clair_pg` ».

## Utilisation

- `uv run pipeline/run.py` : toutes les sources.
- `uv run pipeline/run.py canutes` : une seule source.
- `uv run pipeline/run.py --tables dossiers,textes` : publie seulement ces tables du modèle (défaut : toutes).
- `uv run pipeline/run.py --full-refresh` : publie par remplacement complet au lieu de la fusion.
- `uv run pipeline/run.py --no-publish` : modèle, adaptateur et contrôles, aucun export. Canutes : lac jetable. CLAIR : le lac configuré est attaché en lecture seule (il contient `clair_pg`).
- Échec d'une source : les autres continuent, code 1, base de staging conservée.

## Étapes d'une source

| Ordre | Fichiers | Effet |
|---|---|---|
| 1 | `sql/10_session/` | extensions, ATTACH du lac et du staging |
| 2 | `sql/20_model/<dossier>/NN_*.sql` | crée le modèle et ses contraintes dans `staging.<source>` |
| 3 | `sql/30_adapters/<a>/NN_*.sql` | remplit le modèle (`stub.sql` si le dossier n'a pas de bloc `NN_`) |
| 4 | `sql/40_checks/common/*.sql` | anomalies non bloquantes (dont `controles()` du modèle) |
| 5 | `sql/50_commit/10_ducklake/` | une transaction : tables (modèles `.tmpl`) et contrôles |
| 6 | `sql/50_commit/20_public/` | un Parquet par table, manifeste, `latest.json` |
| 7 | `prune.py` | supprime les lots plus anciens |

Les blocs d'un dossier (modèle ou adaptateur) ne sont jamais exécutés un par un : `compile.py` les compile avec `scripts/compile_model.sh` dans `pipeline/build/run_*` (supprimé en fin d'exécution), et `run.py` exécute le fichier compilé. Les tests utilisent le même `compiled_sql()`. Un fichier `.sql` dont le nom n'est pas `NN_nom.sql` (`^[0-9]{2}_[a-z0-9_]+\.sql$`) arrête le chargement (sauf `stub.sql`).

Les contraintes du modèle (clés, `CHECK`) restent bloquantes : une ligne incohérente arrête la source.

## Contrat `lake.clair_pg`

L'adaptateur CLAIR ne se connecte plus à Postgres : il lit le schéma `clair_pg` du lac DuckLake (attaché sous le nom `lake`), copie des tables `public` de la base CLAIR. `upload_clair_pg.py` le remplit (voir « Copie de la base CLAIR »). Les tables, colonnes et types attendus sont dans `sql/30_adapters/clair/clair_pg_contract.json` ; `tests/fixtures/clair_pg_seed.sql` en donne un jeu minimal.

| Table | Colonnes lues |
|---|---|
| `amendements` | `id, uid, chambre, legislature, texte_ref, dossier_id, numero, numero_ordre, article_vise, alinea_numero, sort, date_depot, date_sort, parlementaire_id, auteur_ref, groupe_ref, amendement_parent_id, dispositif, expose_sommaire, id_discussion_commune, id_discussion_identique, position_discussion_commune, position_discussion_identique, seance_discussion_ref, tri_amendement, created_at, updated_at` |
| `_AmendementCosignataires` | `A` (amendement), `B` (parlementaire) |
| `_AmendementToScrutin` | `A` (amendement), `B` (scrutin) |
| `commissions` | `organe_ref, chambre, type, nom, nom_court, date_debut, date_fin, created_at, updated_at` |
| `dossiers_legislatifs` | `id, uid, titre, titre_court, procedure_code, procedure_libelle, etat, date_depot, date_adoption, loi_numero, loi_titre, loi_date_jo, url_legifrance, created_at, updated_at` |
| `groupes_politiques` | `id, source_id, chambre, nom, nom_complet, couleur, logo_url, position, created_at, updated_at` |
| `interventions` | `id, seance_id, seance_uid, reunion_id, chambre, date, type, contenu, parlementaire_id, ordre, ordre_absolu, orateur_nom, orateur_prenom, orateur_qualite, source_uid, amendements_vises` (liste), `est_presidence, dossier_id, created_at, updated_at` |
| `intervention_scrutin` | `intervention_id, scrutin_id, created_at, updated_at` |
| `mandats` | `source_uid, parlementaire_id, organe_ref, type_organe, institution, qualite, date_debut, date_fin, created_at, updated_at` |
| `mandats_parlementaires` | `id, personne_id, chambre, legislature, date_debut, date_fin, groupe_id, circonscription_id, created_at, updated_at` |
| `parlementaires` | `id, slug, chambre, nom, prenom, sexe, date_naissance, lieu_naissance, profession, photo_url, twitter, facebook, email, site_web, source_id, source_data` (JSON), `created_at, updated_at` |
| `parlementaires_identifiants` | `personne_id, chambre, source_id` |
| `declarations_hatvp` | `parlementaire_id, url_dossier` |
| `reunions` | `id, uid, type, etat, date_debut, date_fin, lieu, organe_ref, created_at, updated_at` |
| `scrutins` | `id, numero, date, titre, type_vote, nature_vote, sort, nombre_votants, nombre_pour, nombre_contre, nombre_abstention, chambre, session, seance_ref, dossier_id, amendement_id, demandeur_texte, source_data` (JSON), `created_at, updated_at` |
| `textes_articles` | `texte_ref, chambre, dossier_id, numero, ordre, libelle, contenu, created_at, updated_at` |
| `votes` | `scrutin_id, parlementaire_id, position, par_delegation, created_at, updated_at` |
| `circonscriptions` | `id, type, departement, numero, nom, created_at, updated_at` |

## Copie de la base CLAIR

`upload_clair_pg.py` lit la base PostgreSQL locale `clair` (lecture seule) et écrit les tables et colonnes du contrat dans `lake.clair_pg`, en une transaction. Les types sont convertis vers ceux du contrat.

```bash
# Essai local complet (catalogue fichier) : copie, run.py clair, bilan de lake.dw_clair
uv run python -m pipeline.upload_clair_pg --dry-run pipeline/.staging/dry_run
# Lac configuré par DUCKLAKE_* et S3_* (écriture) ; --replace si les tables existent
uv run --env-file .env python -m pipeline.upload_clair_pg
```

La source se change avec `--source 'dbname=… host=…'` (mot de passe dans `~/.pgpass`).

## Identifiants CLAIR

Le bloc `00_ids_publies.sql` lit `lake.dw_clair.<table>` (en lecture, aussi avec `--no-publish` et `--full-refresh`). Une clé source déjà publiée garde son `id` ; les autres lignes prennent les suivants du plus grand `id` publié.

| Table | Clé source |
|---|---|
| `imports` | `source_name, jeu_de_donnees` |
| `periodes_legislatives` | `chambre, numero` |
| `organes`, `dossiers`, `textes`, `amendements`, `reunions`, `scrutins`, `interventions` | `code_<objet>` (`code_dossier`…) |
| `circonscriptions` | `code` |
| `personnes` | `slug` |
| `articles` | `texte_id, numero` ; emplacement : `texte_id, libelle` |
| `mandats` | `personne_id, organe_id, qualite, date_debut` |

## Noms des tables et des colonnes

Les identifiants du modèle sont déclarés en majuscules (`DOSSIERS.ID`) : le lac, les Parquet publics (`DOSSIERS.parquet`) et les noms de colonnes les gardent ainsi. DuckDB ignore la casse dans les requêtes ; les fichiers et les clés de résultats, non. `checks` est écrite en minuscules par `run.py`. Aucune colonne ne porte un mot-clé SQL : identifiants source `code_<objet>` (`code_dossier`, `code_texte`… ; vues : `code_sous_amendement`), types `period_type`, `organe_type` (`organes`, `groupes_politiques`), `reunion_type`, `intervention_type`, `coordonnee_type` (`personne_coordonnees`), `organe_lien_type` (`organe_liens`), puis `procedure_dossier`, `position_vote` (`votes`) et `source_name` (`imports`, `personne_*`).

Un lac publié avant ces noms est à reconstruire : supprimer le schéma `lake.dw_<source>` puis recharger (`--full-refresh` ne suffit pas, le bloc `00_ids_publies.sql` lit les anciennes colonnes ; les `id` sont réattribués). `lake.clair_pg` n'est pas concerné.

Les schémas de sortie s'appellent `lake.dw_<source>`. Un lac publié avant ce préfixe garde ses anciens schémas `clair` et `canutes` : ils ne sont plus lus ni mis à jour, et le premier chargement réattribue les `id`.

## Publication

Chaque table du modèle est publiée dans `lake.dw_<source>.<table>` par un modèle rendu par `run.py` (placeholders `{source}`, `{table}`, `{key}`, `{columns}`, plus `{changed}` pour la fusion) :

| Option | Modèle | Effet |
|---|---|---|
| (défaut) | `merge.sql.tmpl` | `MERGE` sur la clé primaire ; ligne mise à jour si une colonne hors clé diffère (`IS DISTINCT FROM`), `created_at`, `updated_at` et `import_id` exceptés ; les lignes absentes de staging sont supprimées par un `DELETE` séparé (DuckLake n'accepte qu'une action UPDATE ou DELETE par `MERGE`) |
| `--full-refresh` | `replace.sql.tmpl` | table supprimée puis recréée depuis staging (schéma du modèle) |

- La clé et les colonnes viennent du modèle (`duckdb_constraints()`, `duckdb_columns()`) ; les `ENUM` sont publiés en `VARCHAR` (le lac ne les gère pas). La table du lac est créée au premier passage ; si ses colonnes (noms, types) ne sont plus celles du modèle, la fusion échoue et demande `--full-refresh`.
- Tables par défaut : les 28 tables du modèle, relevées avant l'adaptateur (les tables de travail de l'adaptateur sont ignorées). `checks` n'est pas une table du modèle : elle est toujours publiée (ajout des anomalies du chargement, `checks.sql`).
- `--tables a,b` limite la publication à ces tables ; un nom inconnu arrête la source avant l'adaptateur.
- L'export public écrit un Parquet par table du modèle présente dans le lac pour la source, plus `checks` (les tables orphelines sont ignorées) (`table.sql.tmpl`) et les liste dans le champ `files` du manifeste ; `latest.json` est inchangé. Un lot est donc toujours complet, même après un `--tables`.

## Ajouter une source

1. Créer `sql/30_adapters/<dossier>/NN_*.sql` (exécutés par ordre de nom).
2. Ajouter la source à `SOURCES` dans `run.py`.
3. Ajouter `DW_SOURCE_<NOM>_PATH` dans `.env.example`.
4. Ajouter un test.

## Export public et purge

- Seul le dernier lot est conservé. Les manifestes restent : après purge, ils tracent les versions, leurs fichiers n'existent plus.
- Aperçu sans rien supprimer : `uv run pipeline/prune.py --dry-run clair`.
- Sur S3, la suppression passe par l'AWS CLI. Sans elle, le chargement réussit avec un avertissement.
- Un lecteur qui a lu `latest.json` juste avant une publication peut ne plus trouver ses fichiers : il doit relire `latest.json`.

## CI (`.github/workflows/ci-pipeline.yml`)

La CI rejoue en `--no-publish` les sources touchées, avec des Parquet d'exemple. Les tests sont lancés par « CI : backend ».

| Fichiers modifiés (`pipeline/`) | Sources rejouées |
|---|---|
| `sql/30_adapters/<a>/`, `sql/40_checks/<a>/` | la source de `<a>` |
| `README.md`, `tests/` | aucune |
| tout autre fichier (`sql/20_model/`, `sql/40_checks/common/`, `run.py`…) | toutes |

Chaque source est rejouée séparément. L'adaptateur CLAIR lit `lake.clair_pg` : en CI, sans lac, cette source échoue. Tout échec de `clair` est donc toléré (avertissement) : la CI ne vérifie pas son adaptateur. L'échec d'une autre source ou d'une autre étape fait échouer le job.

## Notes DuckLake

- Parquet en zstd : `run.py` (publication) et `upload_clair_pg.py` enregistrent l'option `parquet_compression` dans le catalogue, pour tout le lac. Une écriture de 10 lignes au plus reste dans le catalogue, sans Parquet.
- Chaque catalogue a son propre `DUCKLAKE_DATA_PATH`. Il est enregistré au premier ATTACH : ne pas le changer ensuite.
- Les petites écritures sont inlinées dans le catalogue Postgres (comportement DuckLake, non configuré dans ce dépôt).
- Les `id` sont attribués par source : `lake.dw_clair` et `lake.dw_canutes` se comparent par `code_<objet>`, jamais par `id`.

## Limites connues

- CLAIR : un `id` publié est repris tant que la clé source de la ligne ne change pas (voir « Identifiants CLAIR »). Une clé qui change donne un nouvel `id`.
- CLAIR : `--tables` ne publie qu'une partie des `id` : une ligne nouvelle d'une table non publiée peut recevoir un autre `id` au chargement suivant. Publier toutes les tables.
- La fusion ignore un écart limité à `created_at`, `updated_at` ou `import_id` : la ligne garde ses anciennes valeurs jusqu'à un autre changement.
- Une ligne réécrite reprend toutes les valeurs de staging : sans date de création dans la source, `created_at` devient la date du chargement.
- CLAIR : la table `imports` porte la date du chargement, donc chaque chargement crée un snapshot, même sans changement des sources.
- Un fichier source vide mais valide supprime toutes les lignes de la table correspondante dans le lac.
- L'`id` le plus élevé d'une ligne supprimée peut être réattribué à une nouvelle ligne.
- Deux exécutions simultanées d'une même source ne sont pas protégées.
- La suppression des lots sur S3 n'est pas testée.
- Les bases de staging échouées s'accumulent dans `pipeline/.staging/`, sans nettoyage.
- S3, Postgres distant et mot de passe Postgres : non testés.
- Le secret S3 n'a pas d'option `USE_SSL`.
- Le rôle lecteur n'est pas créé (`sql/00_setup/20_reader_role.sql` reste commenté).
