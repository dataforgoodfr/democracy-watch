# Avancement · Flux de données

Copie annotée du schéma de [architecture/01-flux-donnees.md](../architecture/01-flux-donnees.md).
Mode d'emploi : [README.md](README.md).

**État au 2026-12-08** (commit `f429f6f`), établi d'après le contenu du repo. L'infra hébergée
(Postgres, S3, Meilisearch) n'est pas visible depuis le repo : son état est à confirmer.

```mermaid
flowchart LR
    %% MAJ 2026-12-08 · d'après le repo au commit f429f6f

    subgraph SRC["Sources externes"]
        %% CLAIR : backend/utils/db.py (connexion lecture seule), pas d'adaptateur
        CLAIR[("⏳ CLAIR<br/>dump / Postgres<br/><small>connexion seule, pas d'adaptateur</small>")]
        %% TRI : PR #158 #159 #188
        TRI[("✅ Tricoteuses<br/>Postgres « Canutes »<br/><small>lu par 3 adaptateurs SQL</small>")]
        AUTRES[("⏳ Autres sources<br/>AN, Sénat, Légifrance…")]
    end

    subgraph PIPE["Pipeline DuckDB · GitHub Actions (cron)"]
        direction TB
        %% ADA : pipeline/sql/adapters/tricoteuses/ · PR #158 #159 #188
        ADA["🚧 1. Adaptateurs<br/>un par source<br/><small>Tricoteuses : textes, dossiers, amendements</small>"]
        %% MOD : pipeline/sql/model/legal/denouement_libelles.sql
        MOD["🚧 2. Modèle interne<br/>+ contraintes<br/><small>denouement_libelles seul</small>"]
        %% CHK : pipeline/sql/checks/tricoteuses/
        CHK["🚧 3. Contrôles qualité<br/><small>tests SQL Tricoteuses + snapshots</small>"]
        %% PUB : pipeline/commit/ducklake/ vide
        PUB["⏳ 4. Publication<br/>snapshot tout ou rien"]
        %% IDX : pipeline/commit/search/ vide
        IDX["⏳ 5. Indexation<br/>Meilisearch"]
        ADA --> MOD --> CHK --> PUB --> IDX
    end

    subgraph LAKE["DuckLake · vu par DuckDB comme une seule base"]
        CAT[("⏳ Catalogue = métadonnées<br/>Postgres · base ducklake_catalog<br/>tables, snapshots, liste des fichiers, stats")]
        S3[("⏳ Données = fichiers Parquet<br/>S3 D4G")]
        CAT -. "⏳ référence" .-> S3
    end

    %% MEILI : MEILISEARCH_URL / MEILISEARCH_API_KEY dans .env.example (PR #164)
    MEILI[("🚧 Meilisearch<br/><small>instance hébergée, pas encore alimentée</small>")]
    APPDB[("⏳ Postgres · base app<br/>comptes, suivis, alertes")]
    %% API : backend/api/app/main.py · PR #164
    API["🚧 Back · FastAPI<br/>DuckDB embarqué<br/>(lit le lake via ATTACH 'ducklake:…')<br/><small>route /health seule</small>"]
    %% FRONT : frontend/ · PR #157 #184 #185
    FRONT["🚧 Front · Nuxt 4<br/><small>accueil + page recherche, sans appel API</small>"]
    USER(["Navigateur"])

    %% Liens : linkStyle les compte dans l'ordre d'écriture, à partir de 0.
    %% Les 5 liens ci-dessus (ADA→…→IDX, CAT→S3) portent les numéros 0 à 4.
    CLAIR -- "⏳ lecture SQL" --> ADA
    TRI -- "✅ lecture SQL" --> ADA
    AUTRES -.-> ADA
    PUB -- "⏳ a. écrit les Parquet" --> S3
    PUB -- "⏳ b. commit du snapshot" --> CAT
    IDX -- "⏳ écrit" --> MEILI

    LAKE -.-> API
    MEILI -. "🚧 recherche" .-> API
    APPDB <-- "⏳ lecture / écriture" --> API

    API -- "🚧 JSON" --> FRONT
    FRONT -- "🚧 HTML" --> USER

    %% Notes (liens 16 à 18)
    N1>"📝 Pas encore d'orchestration :<br/>run.sh et pipeline.yml (cron) absents"]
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
    class ADA,MOD,CHK,MEILI,API,FRONT,L2 wip
    class CLAIR,AUTRES,PUB,IDX,CAT,S3,APPDB,L3 todo
    class N1,N2,N3,L4 note

    linkStyle 6 stroke:#2e7d32,stroke-width:2px
    linkStyle 0,1,12,14,15 stroke:#f9a825,stroke-width:2px
    linkStyle 2,3,4,5,7,8,9,10,11,13 stroke:#9e9e9e,stroke-dasharray:4 3
    linkStyle 16,17,18 stroke:#fbc02d,stroke-dasharray:2 2
```

## Détail par bloc

| Bloc | État | Où en est-on | Références |
| --- | --- | --- | --- |
| CLAIR | ⏳ | Connexion Postgres en lecture seule (`backend/utils/db.py`), aucun adaptateur | — |
| Tricoteuses | ✅ | Lu par les adaptateurs SQL `textes`, `dossiers`, `amendements` | [#158](https://github.com/dataforgoodfr/democracy-watch/pull/158), [#159](https://github.com/dataforgoodfr/democracy-watch/pull/159), [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188) |
| Autres sources | ⏳ | Rien dans le repo | — |
| 1. Adaptateurs | 🚧 | Tricoteuses fait (`pipeline/sql/adapters/tricoteuses/`), CLAIR à faire | idem Tricoteuses |
| 2. Modèle interne | 🚧 | Seulement `denouement_libelles` (`pipeline/sql/model/legal/`) | [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188) |
| 3. Contrôles qualité | 🚧 | Tests SQL et snapshots des 3 tables Tricoteuses (`pipeline/sql/checks/tricoteuses/`) | [#158](https://github.com/dataforgoodfr/democracy-watch/pull/158), [#159](https://github.com/dataforgoodfr/democracy-watch/pull/159), [#188](https://github.com/dataforgoodfr/democracy-watch/pull/188) |
| 4. Publication | ⏳ | `pipeline/commit/ducklake/` vide | — |
| 5. Indexation | ⏳ | `pipeline/commit/search/` vide | — |
| DuckLake (catalogue, S3) | ⏳ | Aucun code ; infra à confirmer | — |
| Meilisearch | 🚧 | Variables `MEILISEARCH_*` prévues, pas d'indexation | [#164](https://github.com/dataforgoodfr/democracy-watch/pull/164) |
| Base app | ⏳ | Rien dans le repo | — |
| API | 🚧 | FastAPI avec la seule route `/health` | [#164](https://github.com/dataforgoodfr/democracy-watch/pull/164) |
| Front | 🚧 | Nuxt 4, shadcn, pages accueil et recherche ; `useApi` prêt mais pas utilisé | [#157](https://github.com/dataforgoodfr/democracy-watch/pull/157), [#184](https://github.com/dataforgoodfr/democracy-watch/pull/184), [#185](https://github.com/dataforgoodfr/democracy-watch/pull/185) |
