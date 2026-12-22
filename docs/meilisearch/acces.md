# Accéder au Meilisearch

Meilisearch tourne dans le namespace Kubernetes du projet, sur la plateforme Data For Good. Il
n'est pas exposé sur internet : on y accède par un tunnel.

Ses manifestes ne sont pas dans ce dépôt : ils sont dans le dépôt de la plateforme D4G,
[`d4g-projects-gitops`](https://source.dataforgood.fr/dataforgoodfr/d4g-projects-gitops)
(Forgejo), dossier `apps-projets/projet-democracy-watch/meilisearch/`. Toute modification passe
par une pull request sur ce dépôt, relue et mergée par l'équipe plateforme.

## Les clés

On n'utilise pas la master key au quotidien : chaque usage a sa clé, limitée à ce dont il a
besoin. Chaque clé est une note de la collection Vaultwarden Dev du projet, synchronisée en
Secret du namespace.

| Usage | Variable | Secret | Droits |
|---|---|---|---|
| Indexation | `MEILISEARCH_INDEX_KEY` | `meilisearch-indexation` | documents, index, réglages et tâches sur `dossiers*`, `articles*`, `amendements*` |
| Recherche (API) | `MEILISEARCH_SEARCH_KEY` | `meilisearch-recherche` | `search` sur `dossiers`, `articles`, `amendements` |
| Administration | `MEILI_MASTER_KEY` | `meilisearch` | tous les droits, y compris sur les clés |

Le `*` de la clé d'indexation couvre les index temporaires du swap.

> [!WARNING]
> La master key donne tous les droits sur l'instance : créer, modifier et supprimer les index
> et les clés. Elle ne sert qu'à l'administration ; ne la copiez pas dans votre `.env`.

## Prérequis

Les mêmes que pour le DuckLake : voir [Prérequis](../ducklake/lecture.md#prérequis)
(rôle Dev ou Admin du projet, `kubectl`, `d4gctl`, contexte `d4g-projects`).

## Se connecter

**1. Ouvrir un tunnel**, dans un terminal à laisser ouvert :

```bash
kubectl port-forward svc/meilisearch 7700:7700
```

**2. Charger la clé** dont vous avez besoin, dans un autre terminal :

```bash
export MEILISEARCH_URL=http://localhost:7700
# indexation
export MEILISEARCH_INDEX_KEY=$(kubectl get secret meilisearch-indexation -o jsonpath='{.data.MEILISEARCH_INDEX_KEY}' | base64 -d)
# recherche
export MEILISEARCH_SEARCH_KEY=$(kubectl get secret meilisearch-recherche -o jsonpath='{.data.MEILISEARCH_SEARCH_KEY}' | base64 -d)
```

Vous pouvez aussi copier ces valeurs dans votre `.env` (ignoré par git, cf. `.env.example`).

**3. Vérifier** :

```bash
curl -s $MEILISEARCH_URL/health
# {"status":"available"}
curl -s -H "Authorization: Bearer $MEILISEARCH_INDEX_KEY" $MEILISEARCH_URL/indexes
```
