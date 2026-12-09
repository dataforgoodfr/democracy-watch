# Comment fonctionne la lecture du DuckLake

Une lecture se fait toujours en deux temps, par DuckDB :

1. DuckDB demande au **catalogue** (Postgres `ducklake_catalog`) quels fichiers Parquet forment
   la version courante de la table ;
2. il lit **directement** ces fichiers dans le bucket S3.

Il faut donc deux accès : au Postgres et au bucket. Les commandes sont dans
[lecture.md](lecture.md).

## En local

Le Postgres n'est pas joignable depuis Internet. Chaque étape débloque la suivante ; à droite,
ce qu'elle touche.

```mermaid
flowchart TB
    S1["d4gctl login<br/><i>prouve qui tu es</i>"]
    S2["d4gctl kubeconfig --merge<br/><i>configure kubectl sur le projet</i>"]
    S3["kubectl port-forward svc/base-rw 15432:5432<br/><i>ouvre un tunnel vers le Postgres</i>"]
    S4["kubectl get secret ducklake-lecture / s3<br/><i>récupère mots de passe et clé S3</i>"]
    S5["connect() dans DuckDB<br/><i>lit les données</i>"]

    S1 --> S2 --> S3 --> S4 --> S5

    KC(["Keycloak D4G"])
    CL(["Cluster D4G<br/>namespace projet-democracy-watch"])
    PG[("Postgres<br/>ducklake_catalog")]
    BK[("Bucket S3<br/>Parquet")]

    S1 -.- KC
    S2 -.- CL
    S3 -.- PG
    S4 -.- CL
    S5 -. "a. quels fichiers ?" .- PG
    S5 -. "b. lit les fichiers" .- BK
```

## Dans le cluster (API, pipeline)

Un programme qui tourne dans le namespace n'a ni login ni tunnel. Kubernetes lui passe ses
Secrets en variables d'environnement au démarrage (`ducklake-lecture` pour l'API, `base-app`
pour la pipeline, et `s3`), et `connect()` joint le Postgres directement (`base-rw:5432`).

Ce fonctionnement n'est pas encore tout à fait décidé (#207).

## Où est la configuration

L'infrastructure n'est pas dans ce dépôt : elle est déclarée dans le dépôt de la plateforme
D4G, [`d4g-projects-gitops`](https://source.dataforgood.fr/dataforgoodfr/d4g-projects-gitops)
(Forgejo), dossier `apps-projets/projet-democracy-watch/ducklake/` : le Postgres, la base
`ducklake_catalog`, le compte `ducklake_lecture` et le bucket. Toute modification passe par une
pull request sur ce dépôt, relue et mergée par l'équipe plateforme.

Les Secrets viennent de trois endroits :

| Secret | Contenu | Créé par |
|---|---|---|
| `base-app` | compte `app` (écriture) | Postgres, automatiquement |
| `s3` | clé S3 du projet | la plateforme D4G |
| `ducklake-lecture` | compte `ducklake_lecture` (lecture) | une note Vaultwarden de la collection Dev du projet, copiée dans le cluster |
