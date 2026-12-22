# Suivi d'avancement

Ce dossier reprend les schémas de [docs/architecture](../architecture/) et les annote pour montrer
où en est chaque bloc. Les schémas d'architecture restent la référence : on ne touche ici qu'aux
annotations, pas à la structure.

| Schéma | Source |
| --- | --- |
| [01-flux-donnees.md](01-flux-donnees.md) | [architecture/01-flux-donnees.md](../architecture/01-flux-donnees.md) |

## Les états

| Emoji | Classe | Sens |
| --- | --- | --- |
| ✅ | `done` | Fait : mergé sur `main`, ou inclus dans la PR qui modifie ce rapport |
| 🚧 | `wip` | Commencé : une partie est mergée, ou une PR est ouverte |
| ⏳ | `todo` | Rien dans le repo |
| ⚠️ | `blocked` | Bloqué (dire par quoi dans une note) |
| 📝 | `note` | Note rattachée à un bloc, pas un état |

L'état est donné **deux fois** : par l'emoji et par la couleur. Ainsi, on le lit même quand
l'emoji ou la couleur s'affiche mal.

## Annoter un bloc

**Emoji d'état** en tête du libellé :

```text
ADA["🚧 1. Adaptateurs<br/>un par source"]
```

**Commentaire court** sur une ligne en petit, sous le libellé. Une phrase au plus :

```text
ADA["🚧 1. Adaptateurs<br/>un par source<br/><small>Tricoteuses : textes, dossiers, amendements</small>"]
```

**Couleur** : la ligne `class` en bas du schéma range le bloc dans son état. Changer d'état revient
à déplacer l'identifiant d'une ligne à l'autre :

```text
class TRI,L1 done
class ADA,MOD,CHK,MEILI,API,FRONT,L2 wip
class CLAIR,AUTRES,PUB,IDX,CAT,S3,APPDB,L3 todo
```

Les classes sont définies une fois par schéma (`classDef done …`). Si on ajoute `blocked`, la
définir ainsi :

```text
classDef blocked fill:#fde0e0,stroke:#c62828,color:#1b1b1b
```

## Annoter un lien

- **Emoji** dans l'étiquette : `PUB -- "⏳ a. écrit les Parquet" --> S3`.
- **Couleur** avec `linkStyle`, qui désigne les liens par leur **numéro** : 0 pour le premier lien
  écrit dans le schéma, 1 pour le suivant, etc. Une chaîne `A --> B --> C` compte pour 2 liens.

  ```text
  linkStyle 6 stroke:#2e7d32,stroke-width:2px
  linkStyle 0,1,12,14,15 stroke:#f9a825,stroke-width:2px
  ```

> [!WARNING]
> Ajouter ou retirer un lien décale les numéros de tous ceux qui suivent. Après une telle
> modification, recompter les liens et corriger les lignes `linkStyle`. Pour limiter ce travail,
> écrire les nouveaux liens (dont ceux des notes) **à la fin**.

## Ajouter une note

Une note est un nœud à part, de forme « drapeau », relié au bloc par un trait pointillé sans flèche :

```text
N1>"📝 Pas encore d'orchestration :<br/>run.sh et pipeline.yml (cron) absents"]
N1 -.- PIPE
class N1 note
```

Une note peut viser un bloc ou un groupe entier (`PIPE`, `LAKE`…). Garder peu de notes, sinon le
schéma devient illisible : ce qui est long va dans le tableau sous le schéma.

## Garder la trace : commentaires `%%` et tableau

- Une ligne qui commence par `%%` est un commentaire : elle n'apparaît pas dans le rendu. On s'en
  sert pour noter, au-dessus d'un bloc, d'où vient son état (fichiers, numéros de PR) :

  ```text
  %% ADA : pipeline/sql/adapters/tricoteuses/ · PR #158 #159 #188
  ADA["🚧 1. Adaptateurs<br/>un par source"]
  ```

- Mermaid n'affiche pas de liens cliquables sur GitHub : les liens vers les PR et issues vont dans
  le **tableau « Détail par bloc »** sous le schéma.
- Mettre à jour la date `État au …` en haut de la page et le commentaire `%% MAJ …` à chaque
  changement d'état.

## Mettre à jour après une PR

1. Repérer les blocs et liens que la PR fait avancer.
2. Changer leur emoji et les déplacer dans la bonne ligne `class` ou `linkStyle`.
3. Ajouter le numéro de PR dans le commentaire `%%` du bloc et dans le tableau.
4. Mettre à jour la date.
5. Vérifier le rendu (aperçu Markdown de l'éditeur ou [mermaid.live](https://mermaid.live)).

## Ajouter un schéma

1. Copier le bloc `mermaid` du schéma d'architecture dans un nouveau fichier de ce dossier, avec le
   même nom.
2. Reprendre la légende, les `classDef` et le tableau de `01-flux-donnees.md`.
3. L'ajouter au tableau en haut de ce README.
