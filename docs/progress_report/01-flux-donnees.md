# Avancement · Flux de données

Copie annotée du schéma de [architecture/01-flux-donnees.md](../architecture/01-flux-donnees.md).
Mode d'emploi : [README.md](README.md).

**État au 2026-12-22** (`main` au commit `0c863ee`, plus la PR qui modifie ce rapport), établi
d'après le contenu du repo. L'infra hébergée (Postgres, S3, Meilisearch) n'est pas visible depuis
le repo : son état est à confirmer.

```mermaid
flowchart LR
    %% MAJ 2026-12-22 · d'après le repo au commit 0c863ee + la PR du modèle LOT1

    subgraph SRC["Sources externes"]
        %% CLAIR : provider « clair » (schéma dw_clair) lu par l'API, backend/api/app/providers.py · backend/utils/db.py · pas d'adaptateur pipeline
        CLAIR[("🚧 CLAIR<br/>dump / Postgres<br/><small>lu par l'API, pas d'adaptateur pipeline</small>")]
        %% TRI : PR #158 #159 #188 #172 #222 #221
        TRI[("✅ Tricoteuses<br/>Postgres « Canutes »<br/><small>lu par 6 adaptateurs SQL</small>")]
        AUTRES[("⏳ Autres sources<br/>AN, Sénat, Légifrance…")]
    end

    subgraph PIPE["Pipeline DuckDB · GitHub Actions (cron)"]
        direction TB
        %% ADA : pipeline/sql/adapters/tricoteuses/ · PR #158 #159 #188 #172 #222 #221
        ADA["🚧 1. Adaptateurs<br/>un par source<br/><small>Tricoteuses : 6 tables (textes, dossiers, amendements, organes, personnes, articles)</small>"]
        %% MOD : pipeline/sql/20_model/legal/ (8 blocs) · pipeline/scripts/compile_model.sh · pipeline/compile.py · pipeline/tests/test_model_duckdb.py · cette PR (+ denouement_libelles.sql, PR #188)
        MOD["🚧 2. Modèle interne<br/>+ contraintes<br/><small>LOT1 légal : 8 blocs SQL compilés, testés dans DuckDB</small>"]
        %% CHK : pipeline/sql/checks/tricoteuses/ (5 tables, pas articles) · pipeline/tests/test_sql_dry_run.py · PR #198
        CHK["🚧 3. Contrôles qualité<br/><small>tests SQL Tricoteuses + snapshots, lint SQL</small>"]
        %% PUB : pipeline/commit/ducklake/lake.py (connexion seule, PR #219), pas de publication
        PUB["⏳ 4. Publication<br/>snapshot tout ou rien"]
        %% IDX : pipeline/commit/search/ (.gitkeep seul)
        IDX["⏳ 5. Indexation<br/>Meilisearch"]
        ADA --> MOD --> CHK --> PUB --> IDX
    end

    subgraph LAKE["DuckLake · vu par DuckDB comme une seule base"]
        %% CAT, S3 : connexion pipeline/commit/ducklake/lake.py (PR #219), lecture par l'API (PR #231), docs/ducklake/ ; infra et contenu du lac non vérifiables depuis le repo
        CAT[("🚧 Catalogue = métadonnées<br/>Postgres · base ducklake_catalog<br/>tables, snapshots, liste des fichiers, stats")]
        S3[("🚧 Données = fichiers Parquet<br/>S3 D4G")]
        CAT -. "🚧 référence" .-> S3
    end

    %% MEILI : variables MEILISEARCH_* dans .env.example · docs/meilisearch/acces.md · PR #164 #255 #256
    MEILI[("🚧 Meilisearch<br/><small>instance hébergée, accès et clés documentés, pas encore alimentée</small>")]
    APPDB[("⏳ Postgres · base app<br/>comptes, suivis, alertes")]
    %% API : backend/api/app/ (main.py, core/, un dossier par ressource) · PR #164 #231 · route de recherche commentée dans main.py
    API["🚧 Back · FastAPI<br/>DuckDB embarqué<br/>(lit le lake via ATTACH 'ducklake:…')<br/><small>/health + /api/v0 : dossiers, textes, articles, amendements, organes, groupes, personnes ; pas de recherche</small>"]
    %% FRONT : frontend/ · PR #157 #184 #185 #195 #196 #238 #245
    FRONT["🚧 Front · Nuxt 4<br/><small>accueil + page /search, filtres et recherche simulée, aucun appel API</small>"]
    USER(["Navigateur"])

    %% Liens : linkStyle les compte dans l'ordre d'écriture, à partir de 0.
    %% Les 5 liens ci-dessus (ADA→…→IDX, CAT→S3) portent les numéros 0 à 4.
    CLAIR -- "⏳ lecture SQL" --> ADA
    TRI -- "✅ lecture SQL" --> ADA
    AUTRES -.-> ADA
    PUB -- "⏳ a. écrit les Parquet" --> S3
    PUB -- "⏳ b. commit du snapshot" --> CAT
    IDX -- "⏳ écrit" --> MEILI

    LAKE -. "🚧 lecture" .-> API
    MEILI -. "⏳ recherche" .-> API
    APPDB <-- "⏳ lecture / écriture" --> API

    API -- "⏳ JSON" --> FRONT
    FRONT -- "🚧 HTML" --> USER

    %% Notes (liens 16 à 18)
    N1>"📝 Pas encore d'orchestration :<br/>run.py, run.sh et pipeline.yml (cron) absents"]
    N2>"📝 L'Epic 3 lit aussi Tricoteuses<br/>par son API HTTP, hors pipeline"]
    N3>"📝 Les amendements gardent les uid AN :<br/>à reprendre au passage au modèle interne"]
    N1 -.- PIPE
    N2 -.- TRI
    N3 -.- MOD

    subgraph LEG["Légende"]
        direction LR
        L1["✅ fait"]
        L2["🚧 en cours"]
        L3["⏳ à faire"]
        L4>"📝 note"]
    end

    classDef done fill:#d4f7d4,stroke:#2e7d32,color:#1b1b1b
    classDef wip fill:#fff3c4,stroke:#f9a825,color:#1b1b1b
    classDef todo fill:#eeeeee,stroke:#9e9e9e,stroke-dasharray:4 3,color:#1b1b1b
    classDef note fill:#fffde7,stroke:#fbc02d,color:#5d4037,font-style:italic

    class TRI,L1 done
    class CLAIR,ADA,MOD,CHK,CAT,S3,MEILI,API,FRONT,L2 wip
    class AUTRES,PUB,IDX,APPDB,L3 todo
    class N1,N2,N3,L4 note

    linkStyle 6 stroke:#2e7d32,stroke-width:2px
    linkStyle 0,1,4,11,15 stroke:#f9a825,stroke-width:2px
    linkStyle 2,3,5,7,8,9,10,12,13,14 stroke:#9e9e9e,stroke-dasharray:4 3
    linkStyle 16,17,18 stroke:#fbc02d,stroke-dasharray:2 2
```

## Détail par bloc

| Bloc | État | Où en est-on | Références |
| --- | --- | --- | --- |
| CLAIR | 🚧 | Lu par l'API (provider `clair`, schéma `dw_clair`, exigé au démarrage) ; connexion Postgres en lecture seule (`backend/utils/db.py`) ; aucun adaptateur pipeline | [#231](https://github.com/dataforgoodfr/democracy-watch/pull/231) |
| Tricoteuses | ✅ | Lu par 6 adaptateurs SQL : `textes`, `dossiers`, `amendements`, `organes`, `personnes`, `articles` | [#158](https://github.com/dataforgoodfr/democracy-watch/pull/158), [#159](https://github.com/dataforgoodfr/democracy-watch/pull/159), [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188), [#172](https://github.com/dataforgoodfr/democracy-watch/pull/172), [#221](https://github.com/dataforgoodfr/democracy-watch/pull/221), [#222](https://github.com/dataforgoodfr/democracy-watch/pull/222) |
| Autres sources | ⏳ | Rien dans le repo | — |
| 1. Adaptateurs | 🚧 | Tricoteuses fait (`pipeline/sql/adapters/tricoteuses/`), CLAIR à faire | idem Tricoteuses |
| 2. Modèle interne | 🚧 | LOT1 légal : 8 blocs dans `pipeline/sql/20_model/legal/` (personnes, organes, législatif, séances, liaisons, vues, maintenance du lac), compilés par `pipeline/scripts/compile_model.sh` et `pipeline/compile.py`, testés dans `pipeline/tests/test_model_duckdb.py`. `20_model/app/` vide. L'ancien `pipeline/sql/model/legal/denouement_libelles.sql` est toujours là | cette PR, [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188) |
| 3. Contrôles qualité | 🚧 | Tests SQL et snapshots de 5 tables Tricoteuses (`pipeline/sql/checks/tricoteuses/`, pas `articles`), lint SQL et dry-run DuckDB en CI, tests du modèle | [#158](https://github.com/dataforgoodfr/democracy-watch/pull/158), [#159](https://github.com/dataforgoodfr/democracy-watch/pull/159), [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188), [#198](https://github.com/dataforgoodfr/democracy-watch/pull/198), cette PR |
| 4. Publication | ⏳ | Seule la connexion au lac existe (`pipeline/commit/ducklake/lake.py`) ; pas de snapshot ni d'écriture | [#219](https://github.com/dataforgoodfr/democracy-watch/pull/219) |
| 5. Indexation | ⏳ | `pipeline/commit/search/` ne contient qu'un `.gitkeep` | — |
| DuckLake (catalogue, S3) | 🚧 | Connexion côté pipeline, lecture côté API, docs dans `docs/ducklake/` ; infra et contenu du lac à confirmer | [#219](https://github.com/dataforgoodfr/democracy-watch/pull/219), [#231](https://github.com/dataforgoodfr/democracy-watch/pull/231) |
| Meilisearch | 🚧 | Variables `MEILISEARCH_*` (URL, clés d'indexation et de recherche), doc d'accès `docs/meilisearch/acces.md` ; aucun code d'indexation ni de recherche | [#164](https://github.com/dataforgoodfr/democracy-watch/pull/164), [#255](https://github.com/dataforgoodfr/democracy-watch/pull/255), [#256](https://github.com/dataforgoodfr/democracy-watch/pull/256) |
| Base app | ⏳ | Rien dans le repo | — |
| API | 🚧 | FastAPI : `/health` et `/api/v0` (dossiers, textes, articles, amendements, organes, groupes, personnes), providers `clair` / `tricoteuses`, cache, API simulée ; routeur de recherche commenté dans `main.py` | [#164](https://github.com/dataforgoodfr/democracy-watch/pull/164), [#231](https://github.com/dataforgoodfr/democracy-watch/pull/231) |
| Front | 🚧 | Nuxt 4, shadcn, accueil et page `/search` (affiche la requête), types de filtres, `useMockSearch` sur fixture JSON, histoire ; `useApi` prêt mais aucune page n'appelle l'API | [#157](https://github.com/dataforgoodfr/democracy-watch/pull/157), [#184](https://github.com/dataforgoodfr/democracy-watch/pull/184), [#185](https://github.com/dataforgoodfr/democracy-watch/pull/185), [#195](https://github.com/dataforgoodfr/democracy-watch/pull/195), [#196](https://github.com/dataforgoodfr/democracy-watch/pull/196), [#238](https://github.com/dataforgoodfr/democracy-watch/pull/238), [#245](https://github.com/dataforgoodfr/democracy-watch/pull/245) |
