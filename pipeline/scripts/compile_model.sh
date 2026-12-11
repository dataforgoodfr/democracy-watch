#!/bin/sh
# compile_model.sh — compile les blocs NN_*.sql en un seul fichier SQL (modèle DuckDB).
#
# Usage : compile_model.sh <dossier_blocs> <fichier_sortie> [--check]
#   --check : code 1 si <fichier_sortie> n'est pas à jour (rien n'est écrit).
#
# Les blocs sont concaténés dans l'ordre de leur préfixe numérique. Le résultat ne
# dépend que du contenu des blocs (ni date, ni répertoire courant).
set -eu

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
    echo "usage : compile_model.sh <dossier_blocs> <fichier_sortie> [--check]" >&2
    exit 2
fi
dir=$1
out=$2
check=0
if [ "$#" -eq 3 ]; then
    [ "$3" = "--check" ] || { echo "option inconnue : $3" >&2; exit 2; }
    check=1
fi
[ -d "$dir" ] || { echo "erreur : dossier introuvable : $dir" >&2; exit 1; }

# LC_ALL=C : ordre d'expansion du glob identique à sorted() de Python (octets).
export LC_ALL=C
valid=""
invalid=""
for f in "$dir"/*.sql; do
    [ -f "$f" ] || continue
    name=${f##*/}
    if printf '%s\n' "$name" | grep -Eq '^[0-9]{2}_[a-z0-9_]+\.sql$'; then
        valid="$valid
$name"
    else
        invalid="${invalid:+$invalid, }$name"
    fi
done
if [ -n "$invalid" ]; then
    echo "erreur : fichier(s) .sql dont le nom ne respecte pas NN_nom.sql (deux chiffres, '_', minuscules/chiffres/'_') : $invalid" >&2
    exit 1
fi
valid=${valid#
}
if [ -z "$valid" ]; then
    echo "erreur : aucun bloc dans $dir" >&2
    exit 1
fi
dups=$(printf '%s\n' "$valid" | cut -c1-2 | sort | uniq -d | tr '\n' ' ')
if [ -n "$dups" ]; then
    echo "erreur : préfixes de blocs en double : $dups" >&2
    exit 1
fi

tmp=$(mktemp "${TMPDIR:-/tmp}/compile_model.XXXXXX")
trap 'rm -f "$tmp"' EXIT

cat > "$tmp" <<'BANNER'
-- #####################################################################
-- FICHIER GÉNÉRÉ par compile_model.sh : ne pas le modifier à la main.
-- Modifier les blocs sql/NN_*.sql, puis lancer : compile_model.sh <blocs> <sortie>
-- Vérifier qu'il est à jour : compile_model.sh <blocs> <sortie> --check
-- #####################################################################
BANNER

printf '%s\n' "$valid" | while IFS= read -r name; do
    printf '\n-- >>> bloc sql/%s\n\n' "$name" >> "$tmp"
    # Équivalent de strip("\n") : retire les lignes vides de tête et de fin.
    awk '
        { lines[NR] = $0 }
        END {
            s = 1; e = NR
            while (s <= e && lines[s] == "") s++
            while (e >= s && lines[e] == "") e--
            for (i = s; i <= e; i++) print lines[i]
        }' "$dir/$name" >> "$tmp"
done

if [ "$check" -eq 1 ]; then
    if [ -f "$out" ] && cmp -s "$tmp" "$out"; then
        exit 0
    fi
    echo "$out n'est pas à jour : relancer compile_model.sh" >&2
    exit 1
fi
mkdir -p "$(dirname "$out")"
cp "$tmp" "$out"
