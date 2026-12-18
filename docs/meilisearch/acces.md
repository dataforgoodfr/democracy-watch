# Accéder au Meilisearch

Meilisearch tourne dans le namespace Kubernetes du projet, sur la plateforme Data For Good. Il
n'est pas exposé sur internet : on y accède par un tunnel.

Ses manifestes ne sont pas dans ce dépôt : ils sont dans le dépôt de la plateforme D4G,
[`d4g-projects-gitops`](https://source.dataforgood.fr/dataforgoodfr/d4g-projects-gitops)
(Forgejo), dossier `apps-projets/projet-democracy-watch/meilisearch/`. Toute modification passe
par une pull request sur ce dépôt, relue et mergée par l'équipe plateforme.

> [!WARNING]
> La master key donne tous les droits sur l'instance : créer, modifier et supprimer les index.
> Ne la copiez nulle part ailleurs que dans votre `.env`.

## Prérequis

Les mêmes que pour le DuckLake : voir [Prérequis](../ducklake/lecture.md#prérequis)
(rôle Dev ou Admin du projet, `kubectl`, `d4gctl`, contexte `d4g-projects`).

## Se connecter

**1. Ouvrir un tunnel**, dans un terminal à laisser ouvert :

```bash
kubectl port-forward svc/meilisearch 7700:7700
```

**2. Charger la clé**, dans un autre terminal. Elle vient du Secret `meilisearch` du namespace,
copié depuis la collection Vaultwarden Dev du projet.

```bash
export MEILISEARCH_URL=http://localhost:7700
export MEILISEARCH_API_KEY=$(kubectl get secret meilisearch -o jsonpath='{.data.MEILI_MASTER_KEY}' | base64 -d)
```

Vous pouvez aussi copier ces valeurs dans votre `.env` (ignoré par git, cf. `.env.example`).

**3. Vérifier** :

```bash
curl -s $MEILISEARCH_URL/health
# {"status":"available"}
curl -s -H "Authorization: Bearer $MEILISEARCH_API_KEY" $MEILISEARCH_URL/indexes
```
