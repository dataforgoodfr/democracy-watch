# Audit npm du frontend — à traiter dans une branche dédiée

Constaté le 21/12/2026 après `npm install` dans `frontend/` (Node local v22, alors que
`engines` exige Node ≥ 26 depuis la PR #195).

## Contexte

- Le `package-lock.json` commité dans la PR #195 (`85f925d`, ajout de Histoire) était
  désynchronisé de `package.json` : `npm ci` échouait (`@nuxt/kit@3.21.11`, `errx`,
  `unctx`, `unplugin`… absents du lock). Un `npm install` a resynchronisé le lock ;
  **committer ce lock corrigé**.
- `npm audit` rapporte **39 vulnérabilités** : 1 basse, 26 modérées, 10 hautes, 2 critiques.
  Quasi toutes transitent par des dépendances de développement : `histoire`
  (1.0.0-beta) et la chaîne `shadcn-vue`/`vue-metamorph`. Rien n'est embarqué en
  production, le risque porte surtout sur les postes de dev et le build.

## Critiques

- `cross-spawn` 7.0.0–7.1.0 : injection de commande/arguments **Windows uniquement**
  (batch, guillemets). Corrigeable par `npm audit fix`.

## Hautes

- `node-tar` (~18 avis) : évasion de symlinks à l'extraction, injection dans les en-têtes
  PAX (réécriture de chemin → RCE postinstall possible sous Windows), OOM/DoS.
  Corrigeable par `npm audit fix`.
- `@modelcontextprotocol/server` (via `histoire`) : fuite de messages entre clients,
  épuisement mémoire, confusion de jetons bearer. Corrigeable par `npm audit fix`.
- `zod <4.6.6` : épuisement mémoire sur collections surdimensionnées.
  **Pas de correctif** (Histoire épingle une vieille version).
- `decode-uri-component` : DoS (décodage exponentiel), via `stylus`/`postcss-styl`/`vite`
  pour Histoire. Correctif seulement via `npm audit fix --force`, qui installerait
  `vue-router@5` (rupture) : à éviter.

## Modérées

- `css-what` / `css-select` / `node-html-parser` / `vue-metamorph` / `shadcn-vue` :
  injection CSS et débordement de pile. Pas de correctif.
- `@hono/node-server` : contournement de middleware sur chemins statiques. Corrigeable.

## Actions proposées

1. `npm audit fix` (sans `--force`) : corrige `cross-spawn`, `node-tar`,
   `@modelcontextprotocol/server`, `@hono/node-server`.
2. Committer le `package-lock.json` resynchronisé.
3. Pour le reste (bloqué dans Histoire beta et la toolchain shadcn-vue) : accepter le
   risque (dev-only, vecteurs Windows/DoS de build) ou envisager une alternative ;
   en décider avec les auteurs de la PR #195.
4. Vérifier que la CI/toolchain tolère Node < 26 ou monter Node en v26.
