# Lire les données du DuckLake

Le DuckLake contient les données publiées par la pipeline. DuckDB le voit comme une seule base,
mais il tient en deux morceaux hébergés sur la plateforme Data For Good :

- **le catalogue** : la base Postgres `ducklake_catalog`, qui liste les tables et leurs fichiers ;
- **les données** : des fichiers Parquet dans le bucket S3 `d4g-projet-democracy-watch-lake`.

Le schéma de la lecture est dans [fonctionnement.md](fonctionnement.md), le flux complet dans
[architecture/01-flux-donnees.md](../architecture/01-flux-donnees.md).

> Ne lisez pas les Parquet du bucket directement : sans le catalogue, vous lirez aussi les
> anciennes versions et les lignes supprimées. Passez toujours par DuckDB et le catalogue.

## Prérequis

Le Postgres n'est pas joignable : il faut passer par Kubernetes.

1. Être **Dev ou Admin** du projet sur https://home.dataforgood.fr (un Admin du projet vous nomme).
2. Installer `kubectl` (https://kubernetes.io/docs/tasks/tools/) et `d4gctl`, puis se connecter :

   ```bash
   curl -fsSL https://get.dataforgood.fr | bash
   d4gctl login
   d4gctl kubeconfig --merge
   kubectl config use-context d4g-projects
   kubectl config set-context --current --namespace projet-democracy-watch
   ```

## Lire les données

**1. Ouvrir un tunnel vers le Postgres**, dans un terminal à laisser ouvert (inutile pour
`make dev` et `make check-connections`, qui l'ouvrent eux-mêmes) :

```bash
kubectl port-forward svc/base-rw 15432:5432
```

**2. Charger les identifiants**, dans un autre terminal. Ces commandes lisent
les valeurs dans les Secrets du namespace (`ducklake-lecture` pour Postgres, `s3` pour le bucket).

```bash
secret() { kubectl get secret "$1" -o jsonpath="{.data.$2}" | base64 -d; }
export DUCKLAKE_PG_PORT=15432
export DUCKLAKE_PG_USER=$(secret ducklake-lecture username)
export DUCKLAKE_PG_PASSWORD=$(secret ducklake-lecture password)
export DUCKLAKE_DATA_PATH=s3://d4g-projet-democracy-watch-lake/
export S3_ACCESS_KEY_ID=$(secret s3 ACCESS_KEY_ID)
export S3_ACCESS_SECRET_KEY=$(secret s3 ACCESS_SECRET_KEY)
```

Vous pouvez aussi copier ces valeurs dans votre `.env` (ignoré par git, cf. `.env.example`).

**3. Vérifier la connexion** : la commande affiche le dernier snapshot et les tables.

```bash
uv run python -m pipeline.commit.ducklake.lake
```

**4. Requêter**, en Python :

```python
from pipeline.commit.ducklake.lake import connect

con = connect()  # lecture seule
con.sql("SELECT * FROM lake.dw_canutes.amendements LIMIT 10").show()
```
