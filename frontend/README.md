# Democracy Watch

## Démarrage

Prérequis : [Node.js 26 et npm](https://nodejs.org/en/download) (`nvm use` lit `.nvmrc`).

```bash
npm install
cp .env.example .env
npm run dev
```

Configuration des variables d'environnement dans `.env` :

| Variable              | Défaut                  | Rôle                               |
| --------------------- | ----------------------- | ---------------------------------- |
| `NUXT_PUBLIC_API_URL` | `http://localhost:8000` | URL de l'API vue par le navigateur |

## Commandes

| Commande                    | Rôle                                                         |
| --------------------------- | ------------------------------------------------------------ |
| `npm run dev`               | Serveur de développement                                     |
| `npm run build`             | Build de production (`.output/`)                             |
| `npm run preview`           | Prévisualise le build                                        |
| `npm run generate`          | Génération statique                                          |
| `npm run check`             | Lint + format + typage (`lint`, `format:check`, `typecheck`) |
| `npm run lint` / `lint:fix` | oxlint (avec correction automatique)                         |
| `npm run format`            | Applique Prettier                                            |
| `npm test`                  | Tous les tests                                               |
| `npm run test:unit`         | Tests unitaires (`tests/unit`)                               |
| `npm run test:integration`  | Tests d'intégration (`tests/integration`)                    |
| `npm run test:e2e`          | Tests de bout en bout (`tests/e2e`, Playwright)              |
| `npm run test:watch`        | Tests en mode watch                                          |
| `npm run story:dev`         | Lance le catalogue Histoire en développement                 |
| `npm run story:build`       | Génère le catalogue Histoire statique                        |
| `npm run story:preview`     | Prévisualise le catalogue Histoire généré                    |

## Design system

- [design.css](app/assets/css/design.css) définit les valeurs de référence de Democracy Watch
  (couleurs, espacements, rayons, typographie) sous le préfixe `dw-`.
- [main.css](app/assets/css/main.css) relie ces valeurs au thème Tailwind et shadcn-vue.
  Par exemple, `--primary` reprend `--color-dw-fond-action` en thème clair et
  `--radius-md` reprend `--radius-dw-md`.
- Les [composants Vue](app/components/) utilisent en priorité les classes du thème
  (`bg-primary`, `rounded-md`) et les utilitaires Tailwind standard (`px-4`, `gap-2`).
  Utiliser une classe `dw-*` directement si aucun équivalent ne convient.

Par exemple, [Pill.vue](app/components/ui/pill/Pill.vue) utilise `px-4` pour remplacer
le `px-2` de Badge. La fonction `cn()` reconnaît ces deux classes comme concurrentes,
alors qu'avec `px-dw-4v` elle conserve les deux et laisse l'ordre du CSS décider.

## Histoire

Histoire, son intégration Vue et son intégration Nuxt sont des dépendances de développement
du frontend, installées avec `npm install`. La configuration du catalogue se trouve dans
`histoire.config.ts`. Depuis `frontend/`, lancez Histoire avec `npm run story:dev`.

Les stories sont des fichiers `*.story.vue` placés à côté des composants dans
`app/components/`. Utilisez `<Story>` et `<Variant>` pour documenter les états représentatifs
d'un composant.

Avant de proposer une modification : `npm run check` et `npm test` doivent passer.

## Docker

### Build

```bash
docker build -t democracy-watch-frontend .
```

### Run

> Note : `docker` peut être remplacé par `podman`

```bash
docker run --rm -p 3000:3000 \
  -e NUXT_PUBLIC_API_URL=http://localhost:8000 \
  democracy-watch-frontend
```

Ou avec compose (build + run) :

```bash
docker compose up --build
```

## Outillage agentique (optionnel)

La configuration des assistants est décrite une
seule fois avec [APM](https://github.com/microsoft/apm), puis déployée au format natif de
chaque outil.

```bash
# 1. Installer APM : https://microsoft.github.io/apm

# 2. Depuis frontend/ :
# Option A : tous les harnais détectés
apm install
# Options B : un seul (claude, copilot, codex, opencode, etc.)
apm install --target claude
```

Pour modifier la configuration : éditer `apm.yml`, puis relancer `apm install`.

**Figma** : le serveur demande une authentification OAuth dans le navigateur à la première
utilisation. Aucun jeton n'est stocké dans le repo.

**Sans APM** : ajouter les serveurs MCP à la main dans votre outil, avec les URL de `apm.yml`.
