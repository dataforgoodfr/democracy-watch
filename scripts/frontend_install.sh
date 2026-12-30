#!/bin/sh
# Installe les dépendances du frontend (npm uniquement : package-lock.json + CI).
# Options : --yes (ou DW_INSTALL_CHROMIUM=1) télécharge chromium sans question ;
#           --no  (ou DW_INSTALL_CHROMIUM=0) ne le télécharge pas.
# Sans réponse (pas de terminal, EOF), chromium n'est pas téléchargé.
set -eu

# Résoudre le dépôt depuis le script, pas depuis le répertoire courant.
CDPATH= cd "$(dirname "$0")/.."

chromium=${DW_INSTALL_CHROMIUM:-ask}
for arg in "$@"; do
    case "$arg" in
        --yes) chromium=1 ;;
        --no) chromium=0 ;;
        *) printf '%s\n' "Option inconnue : $arg" >&2; exit 2 ;;
    esac
done

if [ ! -f frontend/package.json ]; then
    printf '%s\n' 'frontend/package.json absent : installation du frontend ignorée.'
    exit 0
fi
if ! command -v npm >/dev/null 2>&1; then
    printf '%s\n' 'npm introuvable : installer Node 26+ (npm inclus) pour le frontend.'
    if command -v bun >/dev/null 2>&1 || command -v pnpm >/dev/null 2>&1; then
        printf '%s\n' 'bun et pnpm ne sont pas pris en charge (package-lock.json, CI en npm).'
    fi
    printf '%s\n' 'Installation du frontend ignorée.'
    exit 0
fi

if command -v node >/dev/null 2>&1; then
    major=$(node -v | sed -n 's/^v\([0-9][0-9]*\)\..*/\1/p')
    if [ -z "$major" ] || [ "$major" -lt 26 ]; then
        printf 'Attention : Node %s détecté, Node 26+ requis (engines).\n' "$(node -v)" >&2
    fi
else
    printf '%s\n' 'Attention : node introuvable, Node 26+ requis.' >&2
fi

# --ignore-scripts : le postinstall télécharge chromium, on le rend optionnel.
printf '%s\n' 'Installation des dépendances du frontend (npm ci)…'
npm --prefix frontend ci --ignore-scripts
npm --prefix frontend exec -- nuxt prepare

if [ "$chromium" = ask ]; then
    printf '%s' 'Installer chromium pour les tests e2e (playwright) ? [o/N] '
    answer=
    IFS= read -r answer || answer=
    printf '\n'
    case "$answer" in
        o|O|oui|OUI|y|Y|yes) chromium=1 ;;
        *) chromium=0 ;;
    esac
fi
if [ "$chromium" = 1 ]; then
    npm --prefix frontend exec -- playwright install chromium
else
    printf '%s\n' 'chromium ignoré (relancer avec --yes ou DW_INSTALL_CHROMIUM=1 pour l’installer).'
fi
printf '%s\n' 'Frontend installé.'
