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

## Avertissements Nuxt à traiter dans la même branche

`npx nuxt typecheck` (et `npm run check`) passe (0 erreur TypeScript) mais émet 4
avertissements `NUXT_B3011` (« Two component files resolving to the same name »). Constatés
le 21/12/2026, sans lien avec l'audit npm mais à régler pendant la mise à jour des
dépendances shadcn-vue :

| Composant      | Fichiers en conflit (sous `frontend/app/components/ui/`) |
| -------------- | -------------------------------------------------------- |
| `UiButton`     | `button/index.ts`, `button/Button.vue`                   |
| `UiInput`      | `input/index.ts`, `input/Input.vue`                      |
| `UiInputGroup` | `input-group/index.ts`, `input-group/InputGroup.vue`     |
| `UiTextarea`   | `textarea/index.ts`, `textarea/Textarea.vue`             |

- Cause : le dossier `ui/<x>/` contient un `index.ts` (réexports générés par shadcn-vue) et
  un `<X>.vue` qui résolvent tous deux au même nom de composant.
- Pistes : exclure les `index.ts` de l'auto-import (`components.dirs` avec `ignore` dans
  `nuxt.config.ts`), ou ajuster le préfixe des dossiers. Sans effet fonctionnel pour
  l'instant, seulement du bruit dans la sortie de `typecheck`.
- Les autres composants `ui/` ne sont pas concernés.
