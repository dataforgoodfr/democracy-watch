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

**1. Ouvrir un tunnel vers le Postgres**, dans un terminal à laisser ouvert :

```bash
kubectl port-forward -n projet-democracy-watch svc/base-rw 15432:5432
```

**2. Écrire les identifiants**, dans un autre terminal :

```bash
make lake-env
```

La cible lit les Secrets du namespace (`ducklake-lecture` pour Postgres, `s3` pour le bucket) et
écrit `.env.lecture` (ignoré par git, mode 600). Elle n'affiche aucune valeur et ne touche pas au
`.env`.

Le Secret `ducklake-lecture` et le rôle `ducklake_lecture` n'existent pas encore (à créer par
l'équipe plateforme) : en attendant, la commande échoue, le dit et n'écrit rien.

> [!WARNING]
> La clé du Secret `s3` permet aussi d'écrire et de supprimer dans le bucket. Ne partagez pas
> `.env.lecture` et supprimez-le quand vous n'en avez plus besoin.

**3. Vérifier la connexion** : la commande affiche le dernier snapshot et les tables.

```bash
uv run --env-file .env.lecture python -m pipeline.commit.ducklake.lake
```

**4. Requêter**, en Python (script lancé avec `uv run --env-file .env.lecture`) :

```python
from pipeline.commit.ducklake.lake import connect

con = connect()  # lecture seule
con.sql('SELECT * FROM lake.dw_clair."AMENDEMENTS" LIMIT 10').show()
```

## Dans un notebook marimo

marimo n'est pas une dépendance du projet : `--with` l'ajoute le temps de la commande. Depuis la
racine du dépôt, tunnel ouvert :

```bash
PYTHONPATH=. uv run --env-file .env.lecture --with marimo marimo edit
```

Les variables de `.env.lecture` sont alors dans l'environnement du notebook, et `PYTHONPATH=.`
permet d'importer `connect()` comme ci-dessus. Une variable déjà exportée dans votre terminal
l'emporte sur celle du fichier.
