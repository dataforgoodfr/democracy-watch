# AGENTS.md

Règles pour les assistants IA qui travaillent sur ce repo. Les suivre sans exception.

## Projet

Democracy Watch (Data For Good) : outil de suivi du travail parlementaire (textes, articles,
amendements, votes) pour des chargés de plaidoyer associatifs. Données issues du dump CLAIR
dans une base Postgres partagée, recherche via Meilisearch.

## Périmètre

- Ne traiter que l'issue demandée. Pas de refactoring, de fichier ou de dépendance en plus
  sans le demander à l'utilisateur.
- Préférer la solution la plus simple et la stdlib. Pas d'abstraction « pour plus tard ».
- Viser des diffs de moins de 400 lignes. Si la tâche est plus grosse, proposer un découpage.

## Code

- Python ≥ 3.14, dépendances via `uv add` et commandes via `uv run` (jamais `pip install`).
- Commentaires et docstrings en français ; identifiants du code en anglais ; les noms issus
  des données (colonnes CLAIR…) restent tels quels.
- Accès aux sources de données (CLAIR, Tricoteuse, AN) uniquement via leur adaptateur : aucun
  nom de colonne d'une source en dehors de son adaptateur.
- Tout nouveau comportement vient avec un test. Les tests ne touchent jamais la vraie base ni
  Meilisearch (utiliser `monkeypatch`).

## Suivi d'avancement

Si la tâche fait avancer un bloc des schémas de `docs/progress_report/` (par exemple un
adaptateur, une table du modèle ou une route de l'API), proposer à l'utilisateur de mettre à jour
son état en suivant `docs/progress_report/README.md`, avec la PR en commentaire `%%`. Ne pas
modifier la structure des schémas.

## Mesure d'impact

Chaque PR remplit la section « Mesure d'impact » du template (`.github/pull_request_template.md`) :
tokens dépensés et modèle utilisé, au format « PR écrite avec [modèle d'IA], 100k tokens ».
L'information est générée automatiquement depuis les données de session de l'outil (télémétrie),
jamais saisie à la main ni inventée ; elle est indicative (une session peut couvrir plusieurs PR
ou inclure de l'exploration). Pas de check bloquant sur sa présence : on préfère une donnée absente
à une donnée inventée. Ne jamais exagérer ou sous-évaluer le compteur : honnêteté et transparence,
pour optimiser le volume de tokens dépensés.

## Avant de rendre la main

```bash
uv run prek run --all-files
uv run prek run --all-files --hook-stage pre-push
```

Les deux doivent passer (la seconde lance pytest). Ne jamais contourner un hook (`--no-verify`, `# noqa`, `# ty: ignore`)
sans l'expliquer à l'utilisateur.

## Interdits

- Écrire dans la base Postgres ou Meilisearch (ils sont partagés et hébergés).
- Mettre un secret, un dump, un export ou une donnée personnelle dans un fichier suivi par git.
- Committer sur `main`, pousser ou ouvrir une PR sans demande explicite.
