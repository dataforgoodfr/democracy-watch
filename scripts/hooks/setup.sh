#!/bin/sh
set -eu

# Résoudre le dépôt depuis le script, pas depuis le répertoire courant.
CDPATH= cd "$(dirname "$0")/../.."

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

if ! command -v prek >/dev/null 2>&1; then
    manager=
    for candidate in uv npm pnpm bun; do
        if command -v "$candidate" >/dev/null 2>&1; then
            manager=$candidate
            break
        fi
    done
    if [ -z "$manager" ]; then
        printf '%s\n' 'Aucun gestionnaire trouvé. Le choix uv ou bun exécutera son installateur officiel HTTPS.'
        printf '%s' 'Installer uv (1/uv), bun (2/bun), ou annuler (3/autre) ? '
        IFS= read -r choice || fail 'Installation annulée : aucune réponse.'
        case "$choice" in
            1|uv) manager=uv; url=https://astral.sh/uv/install.sh ;;
            2|bun)
                manager=bun; url=https://bun.com/install
                command -v bash >/dev/null 2>&1 || fail 'Bun nécessite bash.'
                command -v unzip >/dev/null 2>&1 || fail 'Bun nécessite unzip.'
                ;;
            *) fail 'Installation annulée.' ;;
        esac
        command -v curl >/dev/null 2>&1 || fail 'Le téléchargement nécessite curl.'
        installer=$(mktemp "${TMPDIR:-/tmp}/dw-hooks.XXXXXXXX")
        trap 'rm -f "$installer"' 0
        trap 'exit 1' HUP INT TERM
        curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 "$url" -o "$installer" ||
            fail 'Échec du téléchargement de l’installateur.'
        if [ "$manager" = uv ]; then
            UV_INSTALL_DIR="$HOME/.local/bin" sh "$installer" ||
                fail 'Échec de l’installation de uv.'
            PATH="$HOME/.local/bin:$PATH"
        else
            BUN_INSTALL="$HOME/.bun" bash "$installer" ||
                fail 'Échec de l’installation de bun.'
            PATH="$HOME/.bun/bin:$PATH"
        fi
        export PATH
        command -v "$manager" >/dev/null 2>&1 || fail "Gestionnaire introuvable : $manager."
    fi
    printf 'Installation de prek via %s…\n' "$manager"
    case "$manager" in
        uv)
            uv tool install prek || fail 'Échec de l’installation de prek.'
            bin_dir=$(uv tool dir --bin)
            ;;
        npm)
            npm install -g @j178/prek || fail 'Échec de l’installation de prek.'
            bin_dir=$(npm prefix -g)/bin
            ;;
        pnpm)
            pnpm add -g @j178/prek || fail 'Échec de l’installation de prek.'
            bin_dir=$(pnpm bin -g)
            ;;
        bun)
            bun install -g @j178/prek || fail 'Échec de l’installation de prek.'
            bin_dir=$(bun pm bin -g)
            ;;
    esac
    PATH="$bin_dir:$PATH"
    export PATH
fi
command -v prek >/dev/null 2>&1 || fail 'prek reste introuvable après installation.'
printf '%s\n' 'Activation des hooks pre-commit, post-commit et pre-push…'
prek install --hook-type pre-commit --hook-type post-commit --hook-type pre-push
printf '%s\n' 'Hooks activés. Aucun contrôle ni installation des dépendances du projet exécuté.'
if [ ! -d frontend/node_modules ]; then
    printf '%s\n' 'Dépendances du frontend absentes : lancer make install-front.'
fi
