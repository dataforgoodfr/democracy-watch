# Avancement des flux de données vers la validation finale

État au 2026-12-10, branche `feature/rar/api_s3_and_makes` (pipeline `run.py` et API par source pas encore sur `main`). Les volumes viennent du lac réel (relevé du 2026-12-10) ; le reste vient du contenu du dépôt. Sans preuve, une case est « à faire ».

Légende : ✅ fait · 🟡 partiel · ⬜ à faire · ➖ sans objet.

Sources : `clair` (publiée dans `lake.dw_clair`) et `canutes` (dossier `tricoteuses`, schéma prévu `lake.dw_canutes`, non publié ; portage reporté).

## Matrice 1 : par table du modèle

Colonnes :

- **remplissage** : la table est publiée dans `lake.dw_<source>` ;
- **analyse** : les données chargées ont été mesurées et les anomalies examinées ;
- **rapport** : cette analyse est écrite dans le dépôt ;
- **comparaison commune** : les deux sources sont comparées sur la table.

| Table (`sql/20_model/legal`) | Lignes clair | clair : remplissage | clair : analyse | clair : rapport | canutes : remplissage | canutes : analyse | canutes : rapport | comparaison commune |
|---|---:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| `SOURCES` | 4 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ➖ |
| `IMPORTS` | 3 | ✅ | 🟡 (a) | 🟡 (a) | ⬜ | ⬜ | ⬜ | ➖ |
| `PERSONNES` | 2 194 | ✅ | ⬜ | ⬜ | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `PERSONNE_FORMATIONS` | 0 | ⬜ (b) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `PERSONNE_ACTIVITES` | 0 | ⬜ (b) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `PERSONNE_IDENTIFIANTS` | 3 552 | ✅ | ⬜ | ⬜ | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `PERSONNE_COORDONNEES` | 2 391 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `PERIODES_LEGISLATIVES` | 27 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `ORGANES` | 3 265 | ✅ | ⬜ | ⬜ | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `GROUPES_POLITIQUES` | 46 | ✅ | ⬜ | ⬜ | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `CIRCONSCRIPTIONS` | 686 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `MANDATS` | 51 042 | ✅ | ⬜ (c) | ⬜ (c) | ⬜ | ⬜ | ⬜ | ⬜ |
| `DOSSIERS` | 21 512 | ✅ | ⬜ (c) | ⬜ (c) | 🟡 (g) | ⬜ | ⬜ | ⬜ |
| `TEXTES` | 2 236 | ✅ | 🟡 (a) | 🟡 (a) | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `ARTICLES` | 33 463 | ✅ | 🟡 (a) | 🟡 (a) | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `AMENDEMENTS` | 667 888 | ✅ (d) | 🟡 (a) | 🟡 (a) | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `REUNIONS` | 11 305 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `SCRUTINS` | 22 289 | ✅ | 🟡 (a) | 🟡 (a) | ⬜ | ⬜ | ⬜ | ⬜ |
| `VOTES` | 3 942 314 | ✅ | ⬜ (c) | ⬜ (c) | ⬜ | ⬜ | ⬜ | ⬜ |
| `INTERVENTIONS` | 1 434 028 | ✅ (e) | 🟡 (a) | 🟡 (a) | ⬜ | ⬜ | ⬜ | ⬜ |
| `ORGANE_LIENS` | 0 | ⬜ (b) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `ARTICLE_FILIATIONS` | 9 062 | 🟡 (f) | 🟡 (f) | 🟡 (f) | ⬜ | ⬜ | ⬜ | ⬜ |
| `AMENDEMENT_COSIGNATAIRES` | 9 495 249 | ✅ | ⬜ (c) | ⬜ (c) | ⬜ (h) | ⬜ | ⬜ | ⬜ |
| `AMENDEMENT_DISCUSSIONS` | 615 348 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `SCRUTIN_AMENDEMENTS` | 14 857 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `SCRUTIN_GROUPES` | 185 250 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `INTERVENTION_AMENDEMENTS` | 120 443 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `INTERVENTION_SCRUTINS` | 350 447 | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |

Notes :

- (a) Mesures sur un instantané CLAIR fourni, pas sur `lake.dw_clair`, et sur une partie des points seulement (amendements sans article, clés composites, unicités, séquences).
- (b) Aucun `INSERT` dans `sql/30_adapters/clair/`.
- (c) Avertissements non analysés : `mandats_qui_se_chevauchent` 482, `dossiers_titre_en_double` 1 345, `votes_groupe_incoherent` 162 070, `auteurs_cosignataires` 157. `denouements_contraires_au_scrutin` (138) n'est pas analysé non plus.
- (d) 15 974 amendements écartés par l'adaptateur, sans analyse ni rapport.
- (e) 3 564 interventions écartées, sans analyse ni rapport.
- (f) Liens déduits par heuristique (même numéro d'article), sans scissions ni fusions.
- (g) Stub (`sql/30_adapters/tricoteuses/stub.sql`) : `DOSSIERS` seulement, non publié dans `lake.dw_canutes`.
- (h) Du SQL hérité traite cet objet (`sql/adapters/tricoteuses/`, contrôles dans `sql/checks/tricoteuses/`), mais ne remplit pas le modèle et `run.py` ne l'exécute pas.

`lake.canutes` (ancien pipeline, 10 tables en minuscules, par exemple `dossiers` 2 459 et `amendements` 109 593 lignes) existe toujours. Il ne compte pas dans la matrice : ce n'est pas `lake.dw_canutes`.

## Matrice 2 : étapes vers un pipeline propre

| # | Étape | clair | canutes | Global | Ce qui bloque | Terminé quand |
|--:|---|:-:|:-:|:-:|---|---|
| 1 | Copie brute | ✅ `lake.clair_pg`, 18 tables | ⬜ | 🟡 | portage canutes reporté | chaque source a sa copie brute ou ses fichiers d'entrée dans le lac ou sur S3 |
| 2 | Adaptateur | ✅ | 🟡 stub `DOSSIERS` | 🟡 | portage reporté ; SQL hérité hors modèle | chaque source remplit les tables du modèle qu'elle peut fournir ; les autres sont déclarées sans objet |
| 3 | Chargement du modèle | ✅ | 🟡 `DOSSIERS` en staging | 🟡 | étape 2 | `run.py` charge chaque source sans violer de contrainte |
| 4 | Contrôles | 🟡 | 🟡 contrôles communs sur le stub | 🟡 | avertissements et lignes écartées sans analyse | chaque avertissement et chaque motif d'écart est analysé, puis corrigé ou accepté par écrit |
| 5 | Publication dans le lac | ✅ `lake.dw_clair` | ⬜ | 🟡 | étapes 2 et 3 | `lake.dw_clair` et `lake.dw_canutes` publiés et à jour |
| 6 | Export public | 🟡 produit en local seulement | ⬜ | 🟡 | pas d'export sur S3 ; étape 5 | un lot complet par source, avec manifeste et `latest.json`, à l'emplacement public |
| 7 | API | 🟡 routes testées sur données d'essai | 🟡 `tricoteuses` prévu, rien de publié | 🟡 | étape 5 pour canutes ; branche non fusionnée | l'API fusionnée sur `main` sert les deux sources depuis le lac réel |
| 8 | Indexation de recherche | ⬜ | ⬜ | ⬜ | `sql/50_commit/30_search/` vide | l'index Meilisearch est alimenté à partir de la publication |
| 9 | Comparaison des sources | ➖ | ➖ | ⬜ | `lake.dw_canutes` absent | un rapport par table commune, comparée par `code_<objet>` (jamais par `id`) |
| 10 | Validation finale | ⬜ | ⬜ | ⬜ | étapes 4 et 9 ; critères non écrits | critères de validation écrits, puis acceptés pour chaque table |
| 11 | Nettoyage de l'ancien SQL | ➖ | ⬜ | ⬜ | le portage canutes s'en inspire | `sql/adapters/`, `sql/checks/`, `sql/model/` supprimés, et sort de `lake.canutes` et des anciens schémas décidé |
| 12 | CI | 🟡 | 🟡 | 🟡 | sans lac, `clair` n'est pas rejoué en CI (son échec est toléré) | la CI est verte et rejoue chaque source avec des données d'essai |
